"""Base exception classes for the Lite Agent exception hierarchy."""


class LiteAgentError(Exception):
    """Base exception class for all Lite Agent errors."""


class LiteAgentRuntimeError(LiteAgentError):
    """Base exception class for all Lite Agent runtime errors."""
