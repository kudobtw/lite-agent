"""Telegram messaging channel integration using aiogram."""

import asyncio
import contextlib

from aiogram import Bot, Dispatcher
from aiogram.enums import ChatType
from aiogram.types import Message, ReplyParameters
from loguru import logger

from lite_agent.channels.base import BaseChannel
from lite_agent.channels.utils import split_message
from lite_agent.modules.bus.queue import MessageBus
from lite_agent.modules.bus.schema import InboundMessage, OutboundMessage
from lite_agent.modules.config.schema import TelegramConfig


class TelegramChannel(BaseChannel):
    """Messaging channel adapter for Telegram private conversations.

    Receives messages from authorized Telegram users through bot polling
    and delivers outbound agent responses.
    """

    def __init__(
        self,
        token: str,
        message_bus: MessageBus,
        config: TelegramConfig,
    ) -> None:
        """Initialize the Telegram channel adapter.

        Args:
            token (str): Telegram bot authentication token.
            message_bus (MessageBus): Bus used to publish inbound messages.
            config (TelegramConfig): Telegram-specific channel configuration.
        """
        self.config = config
        self.message_bus = message_bus

        self.bot = Bot(token=token)
        self.dispatcher = Dispatcher()

        self.dispatcher.message.register(self.on_message)

        self._polling_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Start Telegram bot polling as a background task."""
        if self._polling_task is not None:
            logger.warning("Called start() on a running Telegram channel")
            return

        self._polling_task = asyncio.create_task(
            self.dispatcher.start_polling(
                self.bot,
                handle_signals=False,
                handle_as_tasks=False,
                close_bot_session=False,
            )
        )

    async def stop(self) -> None:
        """Stop Telegram bot polling and release client session resources."""
        if self._polling_task is None:
            logger.warning("Called stop() on a stopped Telegram channel")
            return

        try:
            if not self._polling_task.done():
                try:
                    await self.dispatcher.stop_polling()
                except RuntimeError:
                    self._polling_task.cancel()

            with contextlib.suppress(asyncio.CancelledError):
                await self._polling_task

        finally:
            await self.bot.session.close()
            self._polling_task = None

    async def send(self, message: OutboundMessage) -> None:
        """Deliver an outbound message to a Telegram conversation.

        Splits messages exceeding Telegram's message length limit and
        applies reply parameters only to the first message chunk.

        Args:
            message (OutboundMessage): Message to deliver.
        """
        if not message.content:
            return

        reply_parameters: ReplyParameters | None = None

        if message.reply_to:
            reply_parameters = ReplyParameters(
                message_id=int(message.reply_to),
                allow_sending_without_reply=True,
            )

        for i, chunk in enumerate(split_message(message.content, 4096)):
            await self.bot.send_message(
                chat_id=int(message.chat_id),
                text=chunk,
                reply_parameters=reply_parameters if i == 0 else None,
            )

    async def on_message(self, message: Message) -> None:
        """Handle an incoming Telegram message.

        Validates the conversation and sender before publishing a
        normalized inbound message to the message bus.

        Args:
            message (Message): Incoming aiogram message.
        """
        if message.chat.type != ChatType.PRIVATE:
            return

        if message.from_user is None or message.from_user.is_bot:
            return

        if message.from_user.id not in self.config.allowed_user_ids:
            logger.debug(
                "Telegram: Unauthorized user {}",
                message.from_user.id,
            )
            return

        if not message.text:
            return

        inbound = InboundMessage(
            id=str(message.message_id),
            channel="telegram",
            chat_id=str(message.chat.id),
            sender_id=str(message.from_user.id),
            content=message.text,
        )

        await self.message_bus.publish_inbound(inbound)
