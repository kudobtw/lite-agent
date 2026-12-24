import asyncio

from lite_agent.modules.bus.schema import InboundMessage, OutboundMessage


class MessageBus:
    def __init__(
        self, *, max_inbound_messages: int, max_outbound_messages: int
    ) -> None:
        if min(max_inbound_messages, max_outbound_messages) < 1:
            raise ValueError(
                "max_inbound_messages and max_outbound_messages should be positive"
            )

        self._inbound: asyncio.Queue[InboundMessage] = asyncio.Queue(
            maxsize=max_inbound_messages
        )
        self._outbound: asyncio.Queue[OutboundMessage] = asyncio.Queue(
            maxsize=max_outbound_messages
        )

    async def publish_inbound(self, message: InboundMessage) -> None:
        await self._inbound.put(message)

    async def consume_inbound(self) -> InboundMessage:
        return await self._inbound.get()

    async def publish_outbound(self, message: OutboundMessage) -> None:
        await self._outbound.put(message)

    async def consume_outbound(self) -> OutboundMessage:
        return await self._outbound.get()

    def outbound_task_done(self) -> None:
        self._outbound.task_done()

    async def join_outbound(self) -> None:
        await self._outbound.join()
