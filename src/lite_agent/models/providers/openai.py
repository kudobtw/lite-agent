"""Inference provider for OpenAI-compatible Chat Completions APIs."""

import json
from json import JSONDecodeError
from typing import Any, ClassVar, overload

from openai import AsyncOpenAI

from lite_agent.core.schemas import (
    InferenceContext,
    ModelOut,
    ToolCall,
    ToolDefinition,
    Usage,
)
from lite_agent.exceptions.configuration import MissingCredential
from lite_agent.models.providers.base import BaseProvider


class OpenAIProvider(BaseProvider):
    """Adapter for OpenAI-compatible model inference endpoints.

    Serializes internal inference contexts into API-compatible requests
    and normalizes provider responses into Lite Agent schemas.
    """

    provider_name: ClassVar[str | None] = "openai"

    @overload
    def __init__(self, api_key: str, base_url: str, *, client: None = None) -> None: ...

    @overload
    def __init__(self, *, client: AsyncOpenAI) -> None: ...

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        *,
        client: AsyncOpenAI | None = None,
    ) -> None:
        """Initialize the OpenAI-compatible inference provider.

        Accepts either connection credentials or a preconfigured client,
        but not both.

        Args:
            api_key (str | None): API authentication credential.
            base_url (str | None): API endpoint base URL.
            client (AsyncOpenAI | None): Preconfigured asynchronous client.

        Raises:
            MissingCredential: If required connection credentials are
                missing or mutually exclusive arguments are supplied.
        """
        if client is None and (not api_key or not base_url):
            raise MissingCredential(
                "Either an API key and base URL, or a client must be provided"
            )

        if client is not None and (api_key is not None or base_url is not None):
            raise MissingCredential(
                "You cannot specify both client and an api_key or base_url param"
            )

        self.client = (
            client
            if client is not None
            else AsyncOpenAI(
                api_key=api_key,
                base_url=base_url,
            )
        )

    @staticmethod
    def _normalize_output(response) -> ModelOut:
        """Convert a provider response into a normalized ModelOut instance."""
        choice = response.choices[0]
        message = choice.message

        tool_calls = []

        for call in message.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments)
            except JSONDecodeError:
                continue

            tool_calls.append(
                ToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=arguments,
                )
            )

        return ModelOut(
            id=response.id,
            content=message.content,
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            usage=Usage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
            )
            if response.usage
            else None,
            model=response.model,
            provider="openai",
            original=response,
        )

    @staticmethod
    def _serialize_messages(context: InferenceContext) -> list[dict]:
        """Convert an inference context into API-compatible message data."""
        serialized = []

        if context.system_prompt is not None:
            serialized.append(
                {
                    "role": "system",
                    "content": context.system_prompt,
                }
            )

        for message in context.messages:
            data: dict[str, Any] = {
                "role": message.role,
                "content": message.content,
            }

            if message.tool_calls:
                data["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments),
                        },
                    }
                    for call in message.tool_calls
                ]

            if message.role == "tool":
                data["tool_call_id"] = message.tool_call_id

            serialized.append(data)

        return serialized

    @staticmethod
    def _serialize_tools(tools: list[ToolDefinition]) -> list[dict]:
        """Convert tool definitions into API-compatible function schemas."""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in tools
        ]

    async def generate(self, *, model: str, context: InferenceContext) -> ModelOut:
        """Perform asynchronous inference through the Chat Completions API.

        Args:
            model (str): Model identifier to use for inference.
            context (InferenceContext): Context supplied to the model.

        Returns:
            ModelOut: Normalized inference response.
        """
        kwargs = {
            "model": model,
            "messages": self._serialize_messages(context),
        }

        if context.tools:
            kwargs["tools"] = self._serialize_tools(context.tools)
            kwargs["tool_choice"] = "auto"

        response = await self.client.chat.completions.create(**kwargs)

        return self._normalize_output(response)
