from pydantic import BaseModel


class InboundMessage(BaseModel):
    id: str
    channel: str
    chat_id: str
    sender_id: str
    content: str

    @property
    def session_key(self) -> str:
        return f"{self.channel}:{self.chat_id}"


class OutboundMessage(BaseModel):
    channel: str
    chat_id: str
    content: str
    reply_to: str | None = None
