"""General application-wide dataclass and BaseModel schema definitions"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from lite_agent.core.enums import AgentEventType


class ToolCall(BaseModel):
    """Represents a frozen tool invocation requested by the model.

    Attributes:
        id (str): Tool Call ID provided by the inference provider.
        name (str): The tool to call.
        arguments (dict[str, Any]): Tool Arguments provided by the model.
    """

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    arguments: dict[str, Any]


class ToolDefinition(BaseModel):
    """Represents a frozen tool definition.

    Attributes:
        name (str): The name of the tool.
        description (str): The description of the tool.
        parameters (dict[str, Any]): JSON Schema describing accepted arguments.
        handler (Callable[..., Awaitable[Any]]): Awaitable callable implementing the tool's behavior.
            Excluded from model serialization.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Awaitable[Any]] = Field(exclude=True)


class ToolResult(BaseModel):
    """Represents a frozen runtime tool result.

    Attributes:
        id (str): The tool result ID.
        name (str): The name of the tool.
        output (Any): Optional result that was returned from the tool. Defaults to None
        error (str | None): Optional Error returned by the tool. Defaults to None
    """

    id: str
    name: str
    output: Any = None
    error: str | None = None

    @property
    def success(self) -> bool:
        """Whether the tool execution completed without an error."""
        return self.error is None


class Usage(BaseModel):
    """Represents token usage for a model inference request.

    Attributes:
        input_tokens (int): Inference Input token count. Defaults to 0
        output_tokens (int): Inference Output token count. Defaults to 0
        total_tokens (int): Inference Total token count (input + output). Defaults to 0
    """

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class ModelOut(BaseModel):
    """Represents a normalized response from a model inference request.

    Attributes:
        id (str): Unique identifier assigned to the inference request by the provider
        model (str): Model name provided by the model provider.
        provider (str): Model provider name provided by the model provider.

        content (str | None): Optional Message content. Defaults to None
        tool_calls (list[ToolCall]): Optional tool call requests provided by the model. Defaults to a blank list.

        finish_reason (str | None): Optional finish reason provided by the model provider. Defaults to None
        usage (Usage | None): Optional model token usage provided by the model provider. Defaults to None

        original (Any): Optional original inference response.
            Only needed for debugging or accessing raw response data.
    """

    id: str
    model: str
    provider: str

    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)

    finish_reason: str | None = None
    usage: Usage | None = None

    original: Any = Field(default=None, exclude=True, repr=False)


class Message(BaseModel):
    """Represents an individual message in a conversation.

    Attributes:
        role (Literal["system", "user", "assistant", "tool", "developer"]): Message role
            - system: System message; System Prompts, and other harness input
            - user: User message (including summarized user messages)
            - assistant: Assistant message
            - tool: Tool output
            - developer: Developer message
        content (str | None): Optional Message content. Defaults to None
        tool_calls (list[ToolCall]): Optional tool call requests provided by the model. Defaults to a blank list.
        tool_call_id (str | None): Optional tool call ID. Defaults to None

    Raises:
        ValueError: If the tool calls or tool call IDs are incompatible with the message role.
    """

    role: Literal["system", "user", "assistant", "tool", "developer"]
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_message(self) -> Self:
        if self.tool_calls and self.role != "assistant":
            raise ValueError("Only assistant messages may contain tool calls")

        if self.role == "tool" and not self.tool_call_id:
            raise ValueError("Tool messages must contain a tool call ID")

        if self.role != "tool" and self.tool_call_id is not None:
            raise ValueError("Only tool messages may contain a tool call ID")

        return self


class InferenceContext(BaseModel):
    """Represents a frozen inference context model that is sent to the LLM.

    Attributes:
        messages (list[Message]): List of messages
        tools (list[ToolDefinition]): List of tool definitions
        system_prompt (str | None): Optional system prompt provided by the harness. Defaults to None
    """

    model_config = ConfigDict(frozen=True)

    messages: list[Message]
    tools: list[ToolDefinition] = Field(default_factory=list)
    system_prompt: str | None = None


@dataclass(frozen=True)
class AgentEvent:
    """Represents an event emitted during agent execution.

    Attributes:
        type (AgentEventType): Category of the emitted event.
        tool_names (tuple[str, ...]): Names of tools requested for execution. Defaults to an empty tuple.
        message (str | None): Additional information associated with the event. Defaults to None.
    """

    type: AgentEventType
    tool_names: tuple[str, ...] = ()
    message: str | None = None
