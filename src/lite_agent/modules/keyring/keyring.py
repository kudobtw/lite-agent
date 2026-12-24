import json
from pathlib import Path
from typing import Any, Final

from boltons.fileutils import atomic_save

from lite_agent.exceptions.configuration import ConfigInvalid
from lite_agent.modules.workspace.workspace import Workspace


class Keyring:
    env_prefix: Final[str] = "LITE_AGENT"

    def __init__(self, workspace: Workspace):
        self.credential_path: Path = workspace.credentials_path

    @staticmethod
    def _get_all(fp: Path) -> dict[str, Any]:
        try:
            with fp.open() as file:
                data = json.load(file)
        except FileNotFoundError:
            return {}

        if not data:
            raise ConfigInvalid()

        return data

    def get(self, key: str) -> str | None:
        return self._get_all(self.credential_path).get(key, None)

    def set(self, key: str, value: Any) -> None:
        data = self._get_all(self.credential_path)
        data[key] = value

        with atomic_save(
            str(self.credential_path), text_mode=True, file_perms=0o600
        ) as file:
            file.write(json.dumps(data, indent=4))  # pyright: ignore[reportOptionalMemberAccess]

    def delete(self, key: str) -> None:
        data = self._get_all(self.credential_path)
        del data[key]

        with atomic_save(
            str(self.credential_path), text_mode=True, file_perms=0o600
        ) as file:
            file.write(json.dumps(data, indent=4))  # pyright: ignore[reportOptionalMemberAccess]
