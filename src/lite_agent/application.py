"""Application initialization and runtime dependency composition."""

from pathlib import Path

from lite_agent.agent.context import ContextBuilder, PromptBuilder, TokenEstimator
from lite_agent.agent.loop import AgentLoop
from lite_agent.agent.runner import AgentRunner
from lite_agent.agent.tools.tool_executor import ToolExecutor
from lite_agent.agent.tools.tool_registry import ToolRegistry
from lite_agent.builtins.tools import BUILTIN_TOOLS
from lite_agent.builtins.tools.filesystem import create_filesystem_tools
from lite_agent.builtins.tools.memory import create_memory_tools
from lite_agent.builtins.tools.sessions import create_session_tools
from lite_agent.channels.base import BaseChannel
from lite_agent.channels.discord import DiscordChannel
from lite_agent.channels.telegram import TelegramChannel
from lite_agent.exceptions.configuration import MissingCredential, NoChannelsEnabled
from lite_agent.gateway import Gateway
from lite_agent.models.factory import ModelFactory
from lite_agent.models.model import Model
from lite_agent.models.providers.openai import OpenAIProvider
from lite_agent.modules.bus.queue import MessageBus
from lite_agent.modules.config.config import ConfigManager
from lite_agent.modules.config.schema import Config, DiscordConfig, TelegramConfig
from lite_agent.modules.keyring.keyring import Keyring
from lite_agent.modules.sessions.manager import SessionManager
from lite_agent.modules.sessions.store import SessionStore
from lite_agent.modules.workspace.workspace import Workspace


class Application:
    """Constructs and manages the Lite Agent application.

    Responsible for loading configuration, initializing the workspace,
    constructing runtime dependencies, and assembling the gateway.

    Attributes:
        DEFAULT_ROOT (Path): Default root directory.
        workspace (Workspace): Application workspace.
        config_manager (ConfigManager): Configuration manager.
        config (Config): Loaded application configuration.
    """

    DEFAULT_ROOT = Path.home() / ".lite-agent/"

    def __init__(self, root_path: Path = DEFAULT_ROOT) -> None:
        """Initialize the application workspace and load its configuration.

        Args:
            root_path (Path): Root directory of the Lite Agent workspace.
        """
        self.workspace = Workspace(root_path)
        self.workspace.initialize()

        self.config_manager = ConfigManager(self.workspace)
        self.config = self.config_manager.load()

    @staticmethod
    def _telegram_register(
        keyring: Keyring, config: TelegramConfig, message_bus: MessageBus
    ) -> tuple[str, BaseChannel]:
        token = keyring.get("telegram")

        if not token:
            raise MissingCredential("Missing the telegram bot token credential")

        name, c = (
            "telegram",
            TelegramChannel(
                token=token,
                message_bus=message_bus,
                config=config,
            ),
        )
        return name, c

    @staticmethod
    def _discord_register(
        keyring: Keyring, config: DiscordConfig, message_bus: MessageBus
    ) -> tuple[str, BaseChannel]:
        token = keyring.get("discord")

        if not token:
            raise MissingCredential("Missing the discord bot token credential.")

        name, c = (
            "discord",
            DiscordChannel(
                token=token,
                message_bus=message_bus,
                config=config,
            ),
        )

        return name, c

    @staticmethod
    def _create_models(factory: ModelFactory, config: Config) -> Model:
        factory.register(OpenAIProvider)
        model = factory.create(
            config.model.provider, config.model.name, config.model.base_url
        )
        return model

    @staticmethod
    def _register_tools(registry: ToolRegistry, tools: list) -> None:
        for tool in tools:
            registry.register(tool.name, tool.handler)

    def _register_channels(
        self, keyring: Keyring, message_bus: MessageBus
    ) -> dict[str, BaseChannel]:
        channel_dict: dict[str, BaseChannel] = {}

        if (
            self.config.channels.discord is not None
            and self.config.channels.discord.enabled
        ):
            k, v = self._discord_register(
                keyring, self.config.channels.discord, message_bus
            )
            channel_dict[k] = v
        if (
            self.config.channels.telegram is not None
            and self.config.channels.telegram.enabled
        ):
            k, v = self._telegram_register(
                keyring, self.config.channels.telegram, message_bus
            )
            channel_dict[k] = v

        if len(channel_dict.keys()) == 0:
            raise NoChannelsEnabled("Enable any channel to start the gateway.")

        return channel_dict

    def _build_gateway(self) -> Gateway:
        """Construct and wire together the application runtime dependencies.

        Initializes session management, model inference, built-in tools,
        context management, the agent loop, and enabled messaging channels.

        Returns:
            Gateway: Fully constructed gateway instance.
        """
        keyring = Keyring(self.workspace)

        session_store = SessionStore(self.workspace.sessions_directory)
        session_manager = SessionManager(session_store)

        tools = [
            *BUILTIN_TOOLS,
            *create_memory_tools(self.workspace.prompt_files),
            *create_filesystem_tools(self.workspace.root / "workspace" / "files"),
            *create_session_tools(session_manager),
        ]

        model_factory = ModelFactory(keyring)

        model = self._create_models(model_factory, self.config)

        tool_registry = ToolRegistry()

        self._register_tools(tool_registry, tools)
        tool_executor = ToolExecutor(
            tool_registry,
            max_concurrency=self.config.tools.max_concurrency,
            timeout_seconds=self.config.tools.timeout_seconds,
        )

        prompt_builder = PromptBuilder(self.workspace.prompt_files)

        context_builder = ContextBuilder(
            prompt_builder=prompt_builder,
            token_estimator=TokenEstimator(),
            max_input_tokens=self.config.context.max_input_tokens,
            tools=tools,
        )

        agent_runner = AgentRunner(
            model=model,
            tool_executor=tool_executor,
            context_builder=context_builder,
            max_iterations=self.config.agent.max_iterations,
        )

        message_bus = MessageBus(
            max_inbound_messages=self.config.gateway.max_inbound_messages,
            max_outbound_messages=self.config.gateway.max_outbound_messages,
        )

        agent_loop = AgentLoop(
            bus=message_bus, agent_runner=agent_runner, session_manager=session_manager
        )

        channels: dict[str, BaseChannel] = self._register_channels(keyring, message_bus)

        return Gateway(
            message_bus=message_bus, agent_loop=agent_loop, channels=channels
        )

    async def run(self) -> None:
        """Construct and run the application gateway until shutdown."""
        gateway = self._build_gateway()
        await gateway.run()
