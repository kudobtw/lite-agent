"""Discord messaging channel integration using discord.py."""

import asyncio
import contextlib

import discord
from loguru import logger

from lite_agent.channels.base import BaseChannel
from lite_agent.channels.utils import split_message
from lite_agent.modules.bus.queue import MessageBus
from lite_agent.modules.bus.schema import InboundMessage, OutboundMessage
from lite_agent.modules.config.schema import DiscordConfig


class DiscordChannel(BaseChannel):
    """Messaging channel adapter for Discord direct messages.

    Receives messages from authorized Discord users, normalizes them
    into inbound messages, and delivers outbound agent responses.
    """

    def __init__(
        self, token: str, message_bus: MessageBus, config: DiscordConfig
    ) -> None:
        """Initialize the Discord channel adapter.

        Args:
            token (str): Discord bot authentication token.
            message_bus (MessageBus): Bus used to publish inbound messages.
            config (DiscordConfig): Discord-specific channel configuration.
        """
        self.config = config

        self._token = token
        self.message_bus = message_bus

        intents = discord.Intents.default()
        intents.message_content = True

        self.client = discord.Client(
            intents=intents,
            allowed_mentions=discord.AllowedMentions(
                everyone=False,
                roles=False,
                users=True,
                replied_user=True,
            ),
        )
        self.client.event(self.on_message)
        self._client_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Start the Discord client as a background task."""
        if self._client_task is not None:
            logger.warning("Called start() on a running instance")
            return

        self._client_task = asyncio.create_task(self.client.start(self._token))

    async def stop(self) -> None:
        """Close the Discord client and terminate its background task."""
        if self._client_task is None:
            logger.warning("Called stop() on a stopped instance")
            return

        try:
            async with asyncio.timeout(60):
                await self.client.close()
                await self._client_task
        except TimeoutError:
            logger.warning(
                "Unresponsive discord client; proceeding with task termination"
            )
            self._client_task.cancel()

            with contextlib.suppress(asyncio.CancelledError):
                await self._client_task

        self._client_task = None

    async def send(self, message: OutboundMessage) -> None:
        """Deliver an outbound message to a Discord conversation.

        Splits messages exceeding Discord's message length limit and
        preserves the reply reference on the first message chunk.

        Args:
            message (OutboundMessage): Message to deliver.
        """
        channel = self.client.get_partial_messageable(int(message.chat_id))
        reference: discord.MessageReference | None = None

        if message.reply_to:
            reference = discord.MessageReference(
                message_id=int(message.reply_to),
                channel_id=int(message.chat_id),
                fail_if_not_exists=False,
            )

        for i, chunk in enumerate(split_message(message.content, 2000)):
            if reference is not None:
                await channel.send(chunk, reference=reference)
            else:
                await channel.send(chunk)

    async def on_message(self, message: discord.Message) -> None:
        """Handle an incoming Discord message.

        Filters unsupported conversations and unauthorized senders before
        normalizing and publishing the message to the message bus.

        Args:
            message (discord.Message): Incoming Discord message.
        """
        channel = self.client.get_partial_messageable(message.channel.id)

        if not isinstance(message.channel, discord.DMChannel):
            return

        if message.author.bot:
            return

        if message.author.id not in self.config.allowed_user_ids:
            await channel.send(
                "❌You are not allowed to interact with Lite-Agent 🐋\n"
                "If you believe that you should have permission to interact with the bot, "
                "then please ask for the bot owner to whitelist you in the config file."
            )
            logger.debug(
                "Discord: User {} attempted to interact with Lite-Agent and was stopped",
                message.author.id,
            )
            return

        inbound = InboundMessage(
            id=str(message.id),
            channel="discord",
            chat_id=str(message.channel.id),
            content=message.content,
            sender_id=str(message.author.id),
        )

        await self.message_bus.publish_inbound(inbound)
