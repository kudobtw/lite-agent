from pathlib import Path
from threading import Lock

from boltons.fileutils import atomic_save
from pydantic import Field

from lite_agent.builtins.tools.utils import ToolParams, define_tool
from lite_agent.core.schemas import ToolDefinition

MAX_DOCUMENT_CHARS = 4000


class EmptyParams(ToolParams):
    pass


class UpdateDocumentParams(ToolParams):
    content: str = Field(max_length=MAX_DOCUMENT_CHARS)


def create_memory_tools(
    prompt_files: dict[str, Path],
) -> list[ToolDefinition]:
    user_path = prompt_files["user"]
    memory_path = prompt_files["memory"]

    lock = Lock()

    def read_document(path: Path) -> str:
        with lock:
            if path.is_symlink():
                raise ValueError("Symbolic links are not supported")

            with path.open("r", encoding="utf-8") as file:
                content = file.read(MAX_DOCUMENT_CHARS + 1)

            if len(content) > MAX_DOCUMENT_CHARS:
                raise ValueError("Document exceeds permitted size")

            return content

    def write_document(path: Path, content: str) -> str:
        with lock:
            if path.is_symlink():
                raise ValueError("Symbolic links are not supported")

            with atomic_save(
                str(path),
                text_mode=True,
                file_perms=0o600,
            ) as file:
                file.write(content)  # pyright: ignore[reportOptionalMemberAccess]

        return "Document updated successfully."

    def read_user_profile() -> str:
        return read_document(user_path)

    def update_user_profile(content: str) -> str:
        return write_document(user_path, content)

    def read_memory() -> str:
        return read_document(memory_path)

    def update_memory(content: str) -> str:
        return write_document(memory_path, content)

    return [
        define_tool(
            "read_user_profile",
            "Read the current user profile.",
            EmptyParams,
            read_user_profile,
        ),
        define_tool(
            "update_user_profile",
            "Replace the entire user profile. Preserve existing "
            "information unless intentionally correcting or removing it.",
            UpdateDocumentParams,
            update_user_profile,
        ),
        define_tool(
            "read_memory",
            "Read persistent memories and previous decisions.",
            EmptyParams,
            read_memory,
        ),
        define_tool(
            "update_memory",
            "Replace the entire persistent memory document. Read existing "
            "memory first and preserve relevant information.",
            UpdateDocumentParams,
            update_memory,
        ),
    ]
