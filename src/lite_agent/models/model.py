"""Provider-independent model abstraction."""

from lite_agent.core.schemas import InferenceContext, ModelOut
from lite_agent.models.providers.base import BaseProvider


class Model:
    """Represents a configured model backed by an inference provider.

    Delegates inference requests to the associated provider while
    maintaining a consistent interface for the agent runtime.
    """

    def __init__(self, provider: BaseProvider, model: str) -> None:
        self.provider = provider
        self.model = model

    async def generate(self, *, context: InferenceContext) -> ModelOut:
        """Generate a model response using the supplied inference context.

        Args:
            context (InferenceContext): Input messages, system instructions,
                and available tool definitions.

        Returns:
            ModelOut: Normalized model inference response.
        """
        return await self.provider.generate(model=self.model, context=context)
