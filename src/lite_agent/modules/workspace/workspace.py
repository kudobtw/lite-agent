from importlib.resources import files
from pathlib import Path

from loguru import logger

from lite_agent.core.enums import WorkspacePathStatus
from lite_agent.exceptions.base import LiteAgentRuntimeError


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.required_directories: tuple[Path, ...] = (
            self.root,
            self.root / "sessions",
            self.root / "workspace",
            self.root / "workspace" / "files",
        )
        self._is_initialized: bool = False

    @property
    def root_directory(self) -> Path:
        return self.root

    @property
    def workspace_directory(self) -> Path:
        return self.root / "workspace"

    @property
    def sessions_directory(self) -> Path:
        return self.root / "sessions"

    @property
    def credentials_path(self) -> Path:
        return self.root / "credentials.json"

    @property
    def prompt_files(self) -> dict[str, Path]:
        return {
            "agents": self.root / "workspace" / "AGENTS.md",
            "soul": self.root / "workspace" / "SOUL.md",
            "user": self.root / "workspace" / "USER.md",
            "memory": self.root / "workspace" / "MEMORY.md",
        }

    def initialize(self) -> None:
        logger.info("Initialized workspace")
        workspace_status = self.get_workspace_status()

        if self._is_initialized and workspace_status is WorkspacePathStatus.READY:
            return

        match workspace_status:
            case WorkspacePathStatus.READY:
                pass
            case WorkspacePathStatus.NOT_FOUND:
                self._create_workspace()
            case WorkspacePathStatus.UNSUPPORTED:
                raise LiteAgentRuntimeError("Unsupported workspace status")

        if self.get_workspace_status() is not WorkspacePathStatus.READY:
            raise LiteAgentRuntimeError("Failed to initialize workspace")

        self._is_initialized = True

    def get_workspace_status(self) -> WorkspacePathStatus:
        for p in self.required_directories:
            if not p.exists():
                return WorkspacePathStatus.NOT_FOUND
            if not p.is_dir():
                return WorkspacePathStatus.UNSUPPORTED

        return WorkspacePathStatus.READY

    def _create_workspace(self) -> None:
        for directory in self.required_directories:
            directory.mkdir(
                parents=True,
                exist_ok=True,
                mode=0o700,
            )

        self._initialize_prompt_files()

    def _initialize_prompt_files(self) -> None:
        templates = files("lite_agent.builtins.prompts")

        for path in self.prompt_files.values():
            content = templates.joinpath(path.name).read_text(encoding="utf-8")

            try:
                with path.open("x", encoding="utf-8") as file:
                    file.write(content)
            except FileExistsError:
                pass
