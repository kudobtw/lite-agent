from pydantic import BaseModel, Field

from lite_agent.core.schemas import Message


class Session(BaseModel):
    key: str
    history: list[Message] = Field(default_factory=list)
