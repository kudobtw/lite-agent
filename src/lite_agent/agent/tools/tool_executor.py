"""Concurrent execution of model-requested tool calls."""

import asyncio

from loguru import logger

from lite_agent.agent.tools.tool_registry import ToolRegistry
from lite_agent.core.schemas import ToolCall, ToolResult
from lite_agent.exceptions.configuration import ConfigInvalid


class ToolExecutor:
    """Executes registered tools concurrently with controlled concurrency
    and execution timeouts.

    Resolves tool handlers through the tool registry and converts their
    execution outcomes into standardized tool results.
    """

    def __init__(
        self, tool_registry: ToolRegistry, *, max_concurrency: int, timeout_seconds: int
    ) -> None:
        """Initialize the tool executor.

        Args:
            tool_registry (ToolRegistry): Registry used to resolve tool handlers.
            max_concurrency (int): Maximum number of concurrently executing tools.
                Defaults to 12. Minimum: 1
            timeout_seconds (int): Maximum execution duration of an individual tool call in seconds.
                Defaults to 60. Minimum: 1

        Raises:
            ValueError: If the concurrency limit or timeout is not positive.
        """
        self.tool_registry = tool_registry

        if max_concurrency < 1:
            raise ConfigInvalid("max_concurrency must be positive")
        if timeout_seconds < 1:
            raise ConfigInvalid("timeout_secs must be positive")

        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.timeout_seconds = timeout_seconds

    async def execute_tools(self, tools: list[ToolCall]) -> list[ToolResult]:
        """Execute a batch of tool calls concurrently.

        Args:
            tools (list[ToolCall]): Tool calls requested by the model.

        Returns:
            list[ToolResult]: Execution results in the same order as the
                supplied tool calls.
        """
        tasks: list[asyncio.Task[ToolResult]] = []
        async with asyncio.TaskGroup() as tg:
            for tool in tools:
                task = tg.create_task(self._execute_tool(tool))
                tasks.append(task)

        return [task.result() for task in tasks]

    async def _execute_tool(self, tool: ToolCall) -> ToolResult:
        """Resolve and execute an individual tool call.

        Acquires a concurrency slot and applies the configured execution
        timeout. Tool execution failures are represented as unsuccessful
        tool results rather than propagated as exceptions.

        Args:
            tool (ToolCall): Tool call to execute.

        Returns:
            ToolResult: Result containing the tool output or an error description.
        """
        try:
            handler = self.tool_registry.get(tool.name)
        except ValueError:
            return ToolResult(
                id=tool.id,
                name=tool.name,
                error=f"ValueError: Tool {tool.name} is not registered or is invalid",
            )

        async with self.semaphore:
            try:
                async with asyncio.timeout(self.timeout_seconds):
                    return ToolResult(
                        id=tool.id,
                        name=tool.name,
                        output=await handler(**tool.arguments),
                    )
            except TimeoutError:
                return ToolResult(
                    id=tool.id,
                    name=tool.name,
                    error=f"TimeoutError: Timeout while executing {tool.name=}",
                )
            except Exception as e:  # noqa: BLE001
                logger.error(
                    "Tool {} failed: {}: {}",
                    tool.name,
                    type(e).__name__,
                    e,
                )
                return ToolResult(
                    id=tool.id,
                    name=tool.name,
                    error=f"The runtime was unable to execute tool {tool.name}: {type(e).__name__}",
                )
