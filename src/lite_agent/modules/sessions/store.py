from hashlib import sha256
from pathlib import Path

from lite_agent.core.schemas import Message

from .schema import Session


class SessionStore:
    def __init__(self, sessions: Path) -> None:
        self.sessions = sessions

    def _get_path(self, key: str) -> Path:
        filename = sha256(key.encode("utf-8")).hexdigest()
        return self.sessions / f"{filename}.jsonl"

    def load(self, key: str) -> Session | None:
        path = self._get_path(key)

        try:
            with path.open("r", encoding="utf-8") as file:
                history = [
                    Message.model_validate_json(line) for line in file if line.strip()
                ]
        except FileNotFoundError:
            return None

        return Session(key=key, history=history)

    def append(self, key: str, messages: list[Message]) -> None:
        path = self._get_path(key)

        data = "".join(message.model_dump_json() + "\n" for message in messages)

        with path.open("a", encoding="utf-8") as file:
            file.write(data)

    def delete(self, key: str) -> None:
        self._get_path(key).unlink(missing_ok=True)
