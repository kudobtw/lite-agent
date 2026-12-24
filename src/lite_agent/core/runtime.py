"""Context-local runtime state for concurrent agent execution."""

from contextvars import ContextVar

current_session_key: ContextVar[str | None] = ContextVar(
    "current_session_key",
    default=None,
)
