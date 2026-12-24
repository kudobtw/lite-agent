"""Asynchronous orchestration of incoming messages and agent execution."""

import asyncio
import contextlib

from loguru import logger

from lite_agent.agent.runner import AgentRunner
from lite_agent.core.enums import AgentEventType
from lite_agent.core.runtime import current_session_key
from lite_agent.core.schemas import AgentEvent
from lite_agent.modules.bus.queue import MessageBus
from lite_agent.modules.bus.schema import InboundMessage, OutboundMessage
from lite_agent.modules.sessions.manager import SessionManager


class AgentLoop:
    """Coordinates message processing and agent execution across sessions.

    Consumes inbound messages from the message bus and dispatches them
    to session-specific workers. Messages within the same session are
    processed sequentially, while independent sessions may execute
    concurrently.

    Manages session persistence, agent event notifications, and outbound
    response publishing.
    """

    def __init__(
        self,
        *,
        bus: MessageBus,
        agent_runner: AgentRunner,
        session_manager: SessionManager,
    ) -> None:
        """Initialize the agent loop.

        Args:
            bus (MessageBus): Message bus used for inbound and outbound communication.
            agent_runner (AgentRunner): Runner responsible for model inference
                and tool execution.
            session_manager (SessionManager): Manager responsible for retrieving
                and persisting conversation sessions.
        """
        self.bus = bus
        self.agent_runner = agent_runner
        self.session_manager = session_manager

        self._queues: dict[str, asyncio.Queue[InboundMessage]] = {}
        self._workers: dict[str, asyncio.Task[None]] = {}
        self._running: bool = False

        self._run_task: asyncio.Task[None] | None = None

    async def _process_message(self, message: InboundMessage) -> None:
        """Process an inbound message through the agent runner.

        Retrieves the associated session, establishes the runtime session
        context, and executes the agent with the existing conversation history.

        Publishes agent event notifications, persists successful conversation
        updates, and forwards the generated response through the message bus.

        Args:
            message (InboundMessage): Incoming message to process.
        """

        async def on_event(event: AgentEvent) -> None:
            match event.type:
                case AgentEventType.RUN_FAILED:
                    await self.bus.publish_outbound(
                        OutboundMessage(
                            channel=message.channel,
                            chat_id=message.chat_id,
                            content="⚠️ The Agent Run has failed. "
                            "We recommend checking the gateway logs for more details. "
                            f"Extra: ({event.message}) 🐋",
                        )
                    )

                case AgentEventType.TOOLS_STARTED:
                    await self.bus.publish_outbound(
                        OutboundMessage(
                            channel=message.channel,
                            chat_id=message.chat_id,
                            content=f"🐋 Using tools: {', '.join(event.tool_names)}",
                        )
                    )

        session = self.session_manager.get_or_create(message.session_key)
        start_index = len(session.history)

        token = current_session_key.set(message.session_key)

        try:
            response = await self.agent_runner.run(
                message.content,
                history=session.history,
                on_event=on_event,
            )

        except Exception as e:  # noqa: BLE001
            logger.error(
                "Agent run failed: {}: {}",
                type(e).__name__,
                e,
            )

            await on_event(
                AgentEvent(
                    type=AgentEventType.RUN_FAILED,
                    message=f"Error: {type(e).__name__}",
                )
            )
            return

        finally:
            current_session_key.reset(token)

        self.session_manager.save(session, from_index=start_index)

        await self.bus.publish_outbound(
            OutboundMessage(
                channel=message.channel,
                chat_id=message.chat_id,
                content=response.content or "",
                reply_to=message.id,
            )
        )

    def _enqueue_message(self, message: InboundMessage) -> None:
        """Enqueue an inbound message for session-specific processing.

        Creates a session queue and worker when necessary, preserving FIFO
        ordering within each session.

        Args:
            message (InboundMessage): Incoming message to enqueue.
        """
        session_key = message.session_key

        if not session_key in self._queues:
            self._queues[session_key] = asyncio.Queue()

        self._queues[session_key].put_nowait(message)

        if session_key not in self._workers:
            self._workers[session_key] = asyncio.create_task(
                self._session_worker(session_key)
            )

    async def _session_worker(self, key: str) -> None:
        """Process queued messages sequentially for an individual session.

        Handles message processing failures without interrupting subsequent
        messages and releases session-specific resources when execution ends.

        Args:
            key (str): Identifier of the session being processed.
        """
        queue = self._queues[key]

        try:
            while not queue.empty():
                message = queue.get_nowait()

                try:
                    await self._process_message(message)
                except Exception as e:  # noqa: BLE001
                    logger.error(
                        "Message processing failed: {}: {}", type(e).__name__, e
                    )
                finally:
                    queue.task_done()
        finally:
            del self._queues[key]
            del self._workers[key]

    async def _run(self) -> None:
        """Continuously consume inbound messages and dispatch them to session queues.

        Runs until the agent loop is stopped or its background task is cancelled.
        """
        while self._running:
            message = await self.bus.consume_inbound()
            self._enqueue_message(message)

    async def start(self) -> None:
        """Start the agent loop's background message consumption task."""
        if self._running:
            logger.warning("Called start() on a running loop")
            return

        self._running = True
        self._run_task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        """Stop the agent loop and shut down active session workers.

        Stops consuming inbound messages and coordinates the termination
        of background execution tasks.
        """
        if not self._running:
            logger.warning("Called stop() on a loop that is not running")
            return

        try:
            async with asyncio.timeout(15):
                self._running = False

                if self._run_task is not None:
                    self._run_task.cancel()

                    with contextlib.suppress(asyncio.CancelledError):
                        await self._run_task

                await asyncio.gather(*list(self._workers.values()))
                self._run_task = None

        except TimeoutError:
            logger.error("Graceful shutdown timed out")

        finally:
            self._run_task = None
