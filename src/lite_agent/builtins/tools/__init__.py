"""Built-in tool definitions and factories available to the agent."""

from lite_agent.core.schemas import ToolDefinition

from .current_time import get_current_time_tool, unix_time_tool
from .web import read_url_tool, web_search_tool

BUILTIN_TOOLS: list[ToolDefinition] = [
    read_url_tool,
    web_search_tool,
    get_current_time_tool,
    unix_time_tool,
]
