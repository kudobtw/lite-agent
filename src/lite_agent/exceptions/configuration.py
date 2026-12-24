"""Exceptions related to configuration, credentials, and workspace initialization."""

from lite_agent.exceptions.base import LiteAgentError


class WorkspaceNotReady(LiteAgentError):
    """Raised when an operation requires a properly initialized workspace."""


class ConfigNotFound(LiteAgentError):
    """Raised when the required configuration file cannot be found."""


class ConfigInvalid(LiteAgentError):
    """Raised when the required configuration file is invalid."""


class MissingCredential(LiteAgentError):
    """Raised when a required authentication credential is unavailable."""


class ProviderNotFound(LiteAgentError):
    """Raised when the selected LLM provider could not be found."""


class NoChannelsEnabled(LiteAgentError):
    """Raised when gateway startup is requested without any enabled channels."""
