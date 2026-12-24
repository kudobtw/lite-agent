import time
from datetime import UTC, datetime

from lite_agent.core.schemas import ToolDefinition


async def get_current_time() -> dict[str, str]:
    now = datetime.now(UTC)
    local = now.astimezone()

    return {
        "utc": now.isoformat(timespec="seconds"),
        "local": local.isoformat(timespec="seconds"),
        "timezone": local.tzname() or "Unknown",
    }


async def unix_time() -> int:
    return int(time.time())


get_current_time_tool = ToolDefinition(
    name="get_current_time",
    description="Returns a structure dictionary with the UTC time, local time, and local (Host) timezone.",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
    handler=get_current_time,
)

unix_time_tool = ToolDefinition(
    name="unix_time",
    description="Returns the current Unix Time in seconds",
    parameters={
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
    handler=unix_time,
)
