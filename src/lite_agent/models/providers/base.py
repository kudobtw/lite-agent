"""Abstract interface for model inference providers."""

from abc import ABC, abstractmethod
from typing import ClassVar

from lite_agent.core.schemas import InferenceContext, ModelOut


class BaseProvider(ABC):
    """Defines the common contract for model inference providers.

    Attributes:
        provider_name (ClassVar[str | None]): Default registration name
            of the provider implementation.
    """

    provider_name: ClassVar[str | None] = None

    @abstractmethod
    def __init__(self, *, api_key: str, base_url: str) -> None: ...

    @abstractmethod
    async def generate(self, *, model: str, context: InferenceContext) -> ModelOut:
        """Perform inference using the specified model and context.

        Args:
            model (str): Model identifier to use for inference.
            context (InferenceContext): Context supplied to the model.

        Returns:
            ModelOut: Normalized inference response.
        """
