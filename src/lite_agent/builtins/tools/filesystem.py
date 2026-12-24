from pathlib import Path
from threading import Lock

from boltons.fileutils import atomic_save
from pydantic import Field

from lite_agent.builtins.tools.utils import ToolParams, define_tool
from lite_agent.core.schemas import ToolDefinition

MAX_FILE_CHARS = 50_000


class ListParams(ToolParams):
    path: str = "."
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)


class ReadParams(ToolParams):
    path: str
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=2000, ge=1, le=4000)


class WriteParams(ToolParams):
    path: str
    content: str = Field(max_length=MAX_FILE_CHARS)


class EditParams(ToolParams):
    path: str
    old_text: str = Field(min_length=1)
    new_text: str


def create_filesystem_tools(root: Path) -> list[ToolDefinition]:
    root = root.resolve()
    lock = Lock()

    def resolve_path(path: str) -> Path:
        relative = Path(path)

        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Only workspace-relative paths are allowed")

        target = (root / relative).resolve()

        if not target.is_relative_to(root):
            raise ValueError("Path is outside the permitted workspace")

        return target

    def read_text(path: Path) -> str:
        with path.open("r", encoding="utf-8") as file:
            content = file.read(MAX_FILE_CHARS + 1)

        if len(content) > MAX_FILE_CHARS:
            raise ValueError("File exceeds permitted size")

        return content

    def save_text(path: Path, content: str) -> None:
        if len(content) > MAX_FILE_CHARS:
            raise ValueError("Content exceeds permitted size")

        path.parent.mkdir(parents=True, exist_ok=True)

        with atomic_save(
            str(path),
            text_mode=True,
            file_perms=0o600,
        ) as file:
            file.write(content)  # pyright: ignore[reportOptionalMemberAccess]

    def list_files(
        path: str,
        offset: int,
        limit: int,
    ) -> dict:
        target = resolve_path(path)

        with lock:
            entries = sorted(
                (entry for entry in target.iterdir() if not entry.is_symlink()),
                key=lambda entry: entry.name,
            )

            page = entries[offset : offset + limit]

            return {
                "entries": [
                    {
                        "name": entry.name,
                        "type": ("directory" if entry.is_dir() else "file"),
                    }
                    for entry in page
                ],
                "total": len(entries),
                "next_offset": (
                    offset + limit if offset + limit < len(entries) else None
                ),
            }

    def read_file(
        path: str,
        offset: int,
        limit: int,
    ) -> dict:
        with lock:
            content = read_text(resolve_path(path))

        end = offset + limit

        return {
            "content": content[offset:end],
            "total_chars": len(content),
            "next_offset": end if end < len(content) else None,
        }

    def write_file(path: str, content: str) -> str:
        with lock:
            save_text(resolve_path(path), content)

        return "File written successfully."

    def edit_file(
        path: str,
        old_text: str,
        new_text: str,
    ) -> str:
        with lock:
            target = resolve_path(path)
            content = read_text(target)

            if content.count(old_text) != 1:
                raise ValueError("The target text must occur exactly once")

            updated = content.replace(old_text, new_text, 1)
            save_text(target, updated)

        return "File edited successfully."

    return [
        define_tool(
            "list_files",
            "List files and directories within the workspace.",
            ListParams,
            list_files,
        ),
        define_tool(
            "read_file",
            "Read part of a workspace text file. Use next_offset "
            "to continue reading until it is null.",
            ReadParams,
            read_file,
        ),
        define_tool(
            "write_file",
            "Create or completely replace a workspace text file.",
            WriteParams,
            write_file,
        ),
        define_tool(
            "edit_file",
            "Replace exactly one occurrence of existing text inside a workspace file.",
            EditParams,
            edit_file,
        ),
    ]
