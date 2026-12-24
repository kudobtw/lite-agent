"""Public exception classes exposed by Lite Agent."""

from .base import LiteAgentError, LiteAgentRuntimeError
from .configuration import (
    ConfigInvalid,
    ConfigNotFound,
    MissingCredential,
    NoChannelsEnabled,
    ProviderNotFound,
    WorkspaceNotReady,
)
from .runtime import ExceededContextBudget

__all__ = [
    "ConfigInvalid",
    "ConfigNotFound",
    "ExceededContextBudget",
    "LiteAgentError",
    "LiteAgentRuntimeError",
    "MissingCredential",
    "NoChannelsEnabled",
    "ProviderNotFound",
    "WorkspaceNotReady",
]
