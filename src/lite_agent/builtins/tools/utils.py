import asyncio
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict

from lite_agent.core.schemas import ToolDefinition


class ToolParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


def define_tool(
    name: str,
    description: str,
    params: type[BaseModel],
    handler: Callable[..., Any],
) -> ToolDefinition:
    async def execute(**arguments: Any) -> Any:
        validated = params.model_validate(arguments)

        return await asyncio.to_thread(
            handler,
            **validated.model_dump(),
        )

    return ToolDefinition(
        name=name,
        description=description,
        parameters=params.model_json_schema(),
        handler=execute,
    )
