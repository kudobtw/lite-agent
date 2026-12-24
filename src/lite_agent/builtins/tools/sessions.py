import re

from pydantic import Field

from lite_agent.builtins.tools.utils import ToolParams, define_tool
from lite_agent.core.runtime import current_session_key
from lite_agent.core.schemas import ToolDefinition
from lite_agent.modules.sessions.manager import SessionManager


class SearchHistoryParams(ToolParams):
    query: str = Field(min_length=1, max_length=200)
    limit: int = Field(default=5, ge=1, le=10)


def create_session_tools(
    session_manager: SessionManager,
) -> list[ToolDefinition]:

    def search_session_history(
        query: str,
        limit: int,
    ) -> list[dict]:
        key = current_session_key.get()

        if key is None:
            raise RuntimeError("No active session")

        session = session_manager.get_or_create(key)
        pattern = re.compile(re.escape(query), re.IGNORECASE)

        results = []

        for message in reversed(session.history):
            if message.role not in ("user", "assistant"):
                continue

            content = message.content or ""
            match = pattern.search(content)

            if match is None:
                continue

            start = max(0, match.start() - 150)

            results.append(
                {
                    "role": message.role,
                    "excerpt": content[start : start + 400],
                }
            )

            if len(results) >= limit:
                break

        return results

    return [
        define_tool(
            "search_session_history",
            "Search earlier messages in the current conversation "
            "using a case-insensitive text query. Useful for recovering "
            "information omitted from the active context.",
            SearchHistoryParams,
            search_session_history,
        )
    ]
