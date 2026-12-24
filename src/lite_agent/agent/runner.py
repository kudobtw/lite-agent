"""Iterative model inference and tool execution for individual agent runs."""

import json
from collections.abc import Awaitable, Callable

from lite_agent.agent.context import ContextBuilder
from lite_agent.agent.tools.tool_executor import ToolExecutor
from lite_agent.core.enums import AgentEventType
from lite_agent.core.schemas import AgentEvent, Message, ModelOut
from lite_agent.exceptions.base import LiteAgentRuntimeError
from lite_agent.models.model import Model


class AgentRunner:
    """Executes individual agent runs through iterative model inference.

    Constructs inference contexts, processes model-requested tool calls,
    and incorporates tool results into conversation history until the
    model produces a final response or the iteration limit is reached.
    """

    def __init__(
        self,
        *,
        model: Model,
        tool_executor: ToolExecutor,
        context_builder: ContextBuilder,
        max_iterations: int,
    ) -> None:
        """Initialize the agent runner.

        Args:
            model (Model): Model used for inference.
            tool_executor (ToolExecutor): Executor responsible for processing
                model-requested tool calls.
            context_builder (ContextBuilder): Builder responsible for
                constructing inference contexts.
            max_iterations (int): Maximum number of inference iterations
                permitted per run. Defaults to 5.

        Raises:
            ValueError: If the maximum iteration count is not positive.
        """
        if max_iterations < 1:
            raise ValueError("max_iterations must be positive")

        self.model = model
        self.tool_executor = tool_executor
        self.context_builder = context_builder
        self.max_iterations = max_iterations

    @staticmethod
    def _str_to_user_message(message: str) -> Message:
        """Convert a string into a user-role conversation message.

        Args:
            message (str): User-provided message content.

        Returns:
            Message: Constructed user message.
        """
        return Message(role="user", content=message)

    async def run(
        self,
        message: str,
        *,
        history: list[Message] | None = None,
        on_event: Callable[[AgentEvent], Awaitable[None]] | None = None,
    ) -> ModelOut:
        """Execute an agent run in response to a user message.

        Performs iterative model inference, executes requested tools,
        and incorporates their results into subsequent inference contexts.
        Emits execution events through the optional callback.

        The supplied conversation history is modified in place.

        Args:
            message (str): User-provided message content.
            history (list[Message] | None): Existing conversation history.
                Defaults to None.
            on_event (Callable[[AgentEvent], Awaitable[None]] | None):
                Optional asynchronous callback for agent execution events.
                Defaults to None.

        Returns:
            ModelOut: Final model response containing no pending tool calls.

        Raises:
            LiteAgentRuntimeError: If the maximum iteration count is exceeded.
            ExceededContextBudget: If the mandatory inference context
                exceeds the configured token budget.
        """
        history = history if history is not None else []
        history.append(self._str_to_user_message(message))

        for _ in range(self.max_iterations):
            context = self.context_builder.build(history)

            response = await self.model.generate(context=context)

            history.append(
                Message(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )

            if not response.tool_calls:
                return response

            if on_event is not None:
                await on_event(
                    AgentEvent(
                        type=AgentEventType.TOOLS_STARTED,
                        tool_names=tuple(call.name for call in response.tool_calls),
                    )
                )

            tool_results = await self.tool_executor.execute_tools(response.tool_calls)

            for result in tool_results:
                history.append(
                    Message(
                        role="tool",
                        tool_call_id=result.id,
                        content=json.dumps(
                            result.output
                            if result.success
                            else {"error": result.error},
                            default=str,
                        ),
                    )
                )

        raise LiteAgentRuntimeError("Maximum agent iterations exceeded")
