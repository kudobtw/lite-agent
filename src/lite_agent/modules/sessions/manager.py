from lite_agent.modules.sessions.schema import Session
from lite_agent.modules.sessions.store import SessionStore


class SessionManager:
    def __init__(self, store: SessionStore) -> None:
        self.store = store

    def get_or_create(self, key: str) -> Session:
        session = self.store.load(key)
        if session is None:
            session = Session(key=key)
        return session

    def save(self, session: Session, *, from_index: int) -> None:
        if not 0 <= from_index <= len(session.history):
            raise ValueError("Invalid session index")

        if len(session.history) == from_index:
            return

        new_messages = session.history[from_index:]
        self.store.append(session.key, new_messages)

    def delete(self, key: str) -> None:
        self.store.delete(key)
