"""
Model configuration and onboarding utilities.

Provides interactive CLI functionality for configuring LLM providers,
selecting models, and collecting API credentials.
"""

from pathlib import Path

import questionary

from lite_agent.exceptions.configuration import ConfigNotFound
from lite_agent.modules.cli.console import stdout
from lite_agent.modules.config.config import ConfigManager
from lite_agent.modules.config.schema import (
    ChannelConfig,
    Config,
    DiscordConfig,
    ModelConfig,
    TelegramConfig,
)
from lite_agent.modules.keyring.keyring import Keyring
from lite_agent.modules.workspace.workspace import Workspace


def _configure_model() -> tuple[ModelConfig, str]:
    """
    Interactively configure a model through the CLI.

    Prompts the user to select an API provider, enter the model name,
    provide the API endpoint (if applicable), and supply an API key.

    Returns:
        tuple[ModelConfig, str]: A tuple containing the configured Model instance
        and the API key.

    Raises:
        RuntimeError: Invalid CLI Response
        KeyboardInterrupt: The user interrupts the CLI prompt.
    """

    provider = questionary.select(
        "Select a Provider",
        choices=[
            questionary.Choice("OpenAI", value="openai"),
            questionary.Choice(
                "Chat Completions Compatible API", value="chat_completions"
            ),
        ],
    ).unsafe_ask()

    match provider:
        case "openai":
            provider = "openai"
            base_url = "https://api.openai.com/v1"
        case "chat_completions":
            provider = "openai"
            base_url = questionary.text(
                "Please enter the endpoint base URL:",
            ).unsafe_ask()
        case _:
            raise RuntimeError("Invalid provider or CLI option")

    model_name = questionary.text("Please enter the model name:").unsafe_ask()

    api_key = questionary.password(
        "Enter your API Key: ",
        validate=lambda value: bool(value.strip()) or "API key cannot be empty",
    ).unsafe_ask()

    return ModelConfig(provider=provider, name=model_name, base_url=base_url), api_key


def validate_user_ids(value: str) -> bool | str:
    try:
        ids = [int(id_.strip()) for id_ in value.split(",")]
    except ValueError:
        return "User IDs must be comma-separated integers"

    if any(id_ < 1 for id_ in ids):
        return "User IDs must be positive integers"

    return True


def _configure_channels() -> tuple[ChannelConfig, dict[str, str]]:
    channels = questionary.checkbox(
        "Select a channel:",
        choices=[
            questionary.Choice("Discord", value="discord"),
            questionary.Choice("Telegram", value="telegram"),
        ],
    ).unsafe_ask()

    tokens: dict[str, str] = {}
    discord = None
    telegram = None

    if "discord" in channels:
        discord_token = questionary.password(
            "Please enter your Discord bot token:",
            validate=lambda value: bool(value.strip()) or "Bot token cannot be empty",
        ).unsafe_ask()

        dc_raw_allowed_user_ids = questionary.text(
            "Please enter the authorized Discord User IDs (comma-seperated):",
            validate=validate_user_ids,
        ).unsafe_ask()

        dc_allowed_user_ids = [
            int(id_.strip()) for id_ in dc_raw_allowed_user_ids.split(",")
        ]

        discord = DiscordConfig(enabled=True, allowed_user_ids=dc_allowed_user_ids)
        tokens["discord"] = discord_token

    if "telegram" in channels:
        telegram_token = questionary.password(
            "Please enter your Telegram bot token:",
            validate=lambda value: bool(value.strip()) or "Bot token cannot be empty",
        ).unsafe_ask()

        tg_raw_allowed_user_ids = questionary.text(
            "Please enter the authorized Telegram User IDs (comma-seperated):",
            validate=validate_user_ids,
        ).unsafe_ask()

        tg__allowed_user_ids = [
            int(id_.strip()) for id_ in tg_raw_allowed_user_ids.split(",")
        ]

        tokens["telegram"] = telegram_token
        telegram = TelegramConfig(enabled=True, allowed_user_ids=tg__allowed_user_ids)

    channels = ChannelConfig(telegram=telegram, discord=discord)

    return channels, tokens


def _confirm_configuration(config: Config) -> bool:
    stdout.print("\n[bold cyan]Configuration summary[/bold cyan]")
    stdout.print(f"Provider: {config.model.provider}")
    stdout.print(f"Model: {config.model.name}")
    stdout.print(f"Base URL: {config.model.base_url}")

    return questionary.confirm(
        "Save this configuration?",
        default=True,
    ).unsafe_ask()


def run_onboarding() -> None:
    workspace = Workspace(Path.home() / ".lite-agent")
    config_manager = ConfigManager(workspace)
    keyring = Keyring(workspace)

    try:
        config_manager.load()
    except ConfigNotFound:
        pass
    else:
        stdout.print("Lite Agent is already configured.")
        return

    model, api_key = _configure_model()
    channels, channel_credentials = _configure_channels()

    config = Config(
        model=model,
        channels=channels,
    )

    if not _confirm_configuration(config):
        stdout.print("Onboarding cancelled.")
        return

    workspace.initialize()

    keyring.set(config.model.provider, api_key)

    for key, value in channel_credentials.items():
        keyring.set(key, value)

    config_manager.initialize(config)
