"""Common interface for messaging channel adapters."""

from abc import ABC, abstractmethod

from lite_agent.modules.bus.schema import OutboundMessage


class BaseChannel(ABC):
    """Abstract interface for messaging channel integrations.

    Defines the lifecycle and outbound message delivery operations
    required by the gateway.
    """

    @abstractmethod
    async def start(self) -> None:
        """Start the channel and initialize its messaging connection."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop the channel and release its associated resources."""

    @abstractmethod
    async def send(self, message: OutboundMessage) -> None:
        """Deliver an outbound message through the channel.

        Args:
            message (OutboundMessage): Message to deliver to its destination.
        """
