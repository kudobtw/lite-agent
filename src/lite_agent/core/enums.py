"""General application-wide enum definitions."""

from enum import Enum, StrEnum, auto


class WorkspacePathStatus(Enum):
    """Represents the root workspace status.

    Attributes:
        NOT_FOUND: One or more required workspace paths are missing.
        READY: All required workspace paths exist and have valid types.
        UNSUPPORTED: A workspace path exists but has an unsupported type.
    """

    NOT_FOUND = auto()
    READY = auto()
    UNSUPPORTED = auto()


class AgentEventType(StrEnum):
    """Represents an event emitted during agent execution.

    Attributes:
        TOOLS_STARTED: The agent is about to execute a batch of tools.
        RUN_FAILED: Agent execution has failed.
    """

    TOOLS_STARTED = "tools_started"
    RUN_FAILED = "run_failed"
