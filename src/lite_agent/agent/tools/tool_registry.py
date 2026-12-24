"""Registration and retrieval of executable tool handlers."""

from collections.abc import Awaitable, Callable
from typing import Any


class ToolRegistry:
    """Maintains a registry of named tool handlers.

    Provides centralized registration, retrieval, and removal of
    tool handlers without handling their execution.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., Awaitable[Any]]] = {}

    def register(self, tool_name: str, func: Callable) -> None:
        """Register a tool handler under a unique name.

        Args:
            tool_name (str): Name used to identify the tool.
            func (Callable[..., Awaitable[Any]]): Handler associated with the tool.

        Raises:
            ValueError: If a tool with the same name is already registered.
        """
        if tool_name in self._tools:
            raise ValueError(f"Tool {tool_name!r} is already registered")

        self._tools[tool_name] = func

    def unregister(self, tool_name: str) -> None:
        """Remove a registered tool handler.

        Args:
            tool_name (str): Name of the tool to remove.

        Raises:
            ValueError: If the specified tool is not registered.
        """
        if tool_name not in self._tools:
            raise ValueError(f"Tool {tool_name} is invalid or is not registered")

        del self._tools[tool_name]

    def get(self, tool_name: str) -> Callable[..., Any]:
        """Retrieve a registered tool handler by name.

        Args:
            tool_name (str): Name of the tool to retrieve.

        Returns:
            Callable[..., Awaitable[Any]]: The registered tool handler.

        Raises:
            ValueError: If the specified tool is not registered.
        """
        if tool_name not in self._tools:
            raise ValueError(f"Tool {tool_name} is invalid or is not registered")

        return self._tools[tool_name]
