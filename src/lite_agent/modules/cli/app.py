import asyncio
import sys
from importlib.metadata import version as metadata_version
from typing import Annotated

import typer
from loguru import logger

from lite_agent.application import Application
from lite_agent.exceptions.base import LiteAgentError, LiteAgentRuntimeError
from lite_agent.modules.cli.console import stderr, stdout
from lite_agent.modules.cli.onboard import run_onboarding

app: typer.Typer = typer.Typer(name="lite-agent", no_args_is_help=True)

logger.remove()

logger.add(
    sys.stderr,
    level="DEBUG",
    format=(
        "<green>{time:HH:mm:ss}</green> "
        "<level>{level: <8}</level> "
        "<cyan>[{module}]</cyan> "
        "<level>{message}</level>"
    ),
    diagnose=False,
)


def print_banner() -> None:
    stdout.print(
        "\n🐋 [bold #38BDF8]Lite Agent[/bold #38BDF8] "
        f"[#64748B]{metadata_version('lite-agent')}[/#64748B]\n"
    )


def version_callback(value: bool) -> None:
    if value:
        stdout.print(f"Lite-Agent Version {metadata_version('lite-agent')}")
        raise typer.Exit(0)


@app.callback()
def app_callback(
    _version: Annotated[
        bool, typer.Option("--version", callback=version_callback, is_eager=True)
    ] = False,
) -> None:
    pass


@app.command()
def onboard() -> None:
    try:
        with stdout.screen(hide_cursor=False):
            print_banner()
            run_onboarding()
    except KeyboardInterrupt:
        stdout.print("Cancelled onboarding by user")
        raise typer.Exit(130) from None

    stdout.print("[bold green]✓ Onboarding complete![/bold green]")
    stdout.print("Run 'lite-agent gateway' to get started.")


@app.command()
def gateway() -> None:
    print_banner()

    try:
        asyncio.run(Application().run())

    except LiteAgentRuntimeError as exc:
        stderr.print(
            f"[bold red]Unexpected Runtime Error ({type(exc).__name__}):[/bold red] {exc}"
        )
        raise typer.Exit(code=1) from None

    except LiteAgentError as exc:
        stderr.print(f"[bold red]Error ({type(exc).__name__}):[/bold red] {exc}")
        raise typer.Exit(code=1) from None

    except KeyboardInterrupt:
        logger.info("Lite Agent gateway stopped 🐋")
