"""Exceptions raised during agent and gateway execution."""

from lite_agent.exceptions.base import LiteAgentRuntimeError


class ExceededContextBudget(LiteAgentRuntimeError):
    """Raised when the inference context exceeds the configured token budget."""
