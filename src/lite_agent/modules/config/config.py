from pathlib import Path

from boltons.fileutils import atomic_save

from lite_agent.core.enums import WorkspacePathStatus
from lite_agent.exceptions.configuration import ConfigNotFound, WorkspaceNotReady
from lite_agent.modules.config.schema import Config
from lite_agent.modules.workspace.workspace import Workspace


class ConfigManager:
    def __init__(
        self, workspace: Workspace, *, file_name: Path | str = "lite-agent.json"
    ) -> None:
        self.workspace = workspace
        self.file_name = file_name

    def load(self) -> Config:
        fp = self.workspace.root_directory / self.file_name

        try:
            data = fp.read_text(encoding="utf-8")
        except FileNotFoundError as e:
            raise ConfigNotFound(f"Configuration not found for {fp}") from e

        cfg = Config.model_validate_json(data)
        return cfg

    def save(self, config: Config) -> None:
        fps: str = str(self.workspace.root_directory / self.file_name)

        with atomic_save(fps) as file:
            file.write(config.model_dump_json(indent=4).encode("utf-8"))  # pyright: ignore[reportOptionalMemberAccess]

    def initialize(self, config: Config) -> None:
        if self.workspace.get_workspace_status() is not WorkspacePathStatus.READY:
            raise WorkspaceNotReady()

        fp = self.workspace.root_directory / self.file_name
        try:
            with fp.open("x", encoding="utf-8") as file:
                file.write(config.model_dump_json(indent=4))
        except FileExistsError:
            pass
