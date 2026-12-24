from pydantic import BaseModel, Field


class ModelConfig(BaseModel):
    provider: str
    name: str
    base_url: str


class AgentConfig(BaseModel):
    max_iterations: int = 100


class ToolConfig(BaseModel):
    max_concurrency: int = 12
    timeout_seconds: int = 60


class GatewayConfig(BaseModel):
    max_inbound_messages: int = Field(default=100, ge=1)
    max_outbound_messages: int = Field(default=100, ge=1)


class DiscordConfig(BaseModel):
    enabled: bool = False
    allowed_user_ids: list[int] = Field(default_factory=list)


class TelegramConfig(BaseModel):
    enabled: bool = False
    allowed_user_ids: list[int] = Field(default_factory=list)


class ChannelConfig(BaseModel):
    discord: DiscordConfig | None = None
    telegram: TelegramConfig | None = None


class ContextConfig(BaseModel):
    max_input_tokens: int = Field(default=256000, gt=0)


class Config(BaseModel):
    schema_version: int = 1
    model: ModelConfig
    channels: ChannelConfig

    agent: AgentConfig = Field(default_factory=AgentConfig)
    gateway: GatewayConfig = Field(default_factory=GatewayConfig)
    tools: ToolConfig = Field(default_factory=ToolConfig)
    context: ContextConfig = Field(default_factory=ContextConfig)
