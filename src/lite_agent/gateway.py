"""Gateway lifecycle management and outbound message routing."""

import asyncio
import contextlib

from loguru import logger

from lite_agent.agent.loop import AgentLoop
from lite_agent.channels.base import BaseChannel
from lite_agent.modules.bus.queue import MessageBus


class Gateway:
    """Coordinates the agent runtime and messaging channels.

    Manages component lifecycles, routes outbound messages to their
    respective channels, and coordinates graceful shutdown.

    Attributes:
        message_bus (MessageBus): Shared inbound and outbound message bus.
        agent_loop (AgentLoop): Agent message processing loop.
        channels (dict[str, BaseChannel]): Registered messaging channels.
        task (asyncio.Task[None] | None): Outbound dispatch task.
    """

    def __init__(
        self,
        *,
        message_bus: MessageBus,
        agent_loop: AgentLoop,
        channels: dict[str, BaseChannel],
    ) -> None:
        """Initialize the gateway with its runtime dependencies.

        Args:
            message_bus (MessageBus): Shared message bus.
            agent_loop (AgentLoop): Agent message processing loop.
            channels (dict[str, BaseChannel]): Registered messaging channels.
        """
        self.message_bus = message_bus
        self.agent_loop = agent_loop
        self.channels = channels
        self.task: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        """Indicate whether the outbound dispatch task is active."""
        return self.task is not None and not self.task.done()

    async def start(self) -> None:
        """Start the agent loop, outbound dispatcher, and messaging channels."""
        if self.task is not None:
            logger.error("Requested start() on a running gateway instance")
            return

        await self.agent_loop.start()

        self.task = asyncio.create_task(self._dispatch_outbound())

        for v in self.channels.values():
            await v.start()

    async def stop(self) -> None:
        """Gracefully shut down the gateway and its managed components.

        Stops agent processing, allows pending outbound messages to drain
        within the configured timeout, and terminates the messaging channels
        and outbound dispatcher.
        """
        if self.task is None:
            logger.error("Requested stop() on a stopped gateway instance")
            return

        await self.agent_loop.stop()

        try:
            async with asyncio.timeout(60):
                await self.message_bus.join_outbound()
        except TimeoutError:
            logger.warning("Outbound queue draining timed out")

        for v in self.channels.values():
            await v.stop()

        self.task.cancel()

        with contextlib.suppress(asyncio.CancelledError):
            await self.task

        self.task = None

    async def _dispatch_outbound(self) -> None:
        """Continuously consume and route outbound messages.

        Delivers each message through its corresponding registered channel
        and logs delivery failures without interrupting the dispatch loop.
        """
        while self.running:
            message = await self.message_bus.consume_outbound()

            channel = self.channels.get(message.channel)
            if channel is None:
                logger.warning("Unknown or invalid channel: {}", message.channel)
                continue

            try:
                await channel.send(message)
            except Exception as e:  # noqa: BLE001
                logger.error("Delivery failed: {}: {}", type(e).__name__, e)
            finally:
                self.message_bus.outbound_task_done()

    async def run(self) -> None:
        """Run the gateway until termination and ensure shutdown on exit."""
        try:
            await self.start()

            logger.info("Started gateway")

            if self.task is None:
                raise RuntimeError("Gateway failed to start")

            await asyncio.shield(self.task)
        finally:
            logger.info("Stopping gateway...")
            await self.stop()
