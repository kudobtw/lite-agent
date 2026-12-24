"""Registration and construction of inference models and providers."""

from lite_agent.exceptions.configuration import ProviderNotFound, MissingCredential
from lite_agent.models.model import Model
from lite_agent.models.providers.base import BaseProvider
from lite_agent.modules.keyring.keyring import Keyring


class ModelFactory:
    """Constructs configured model instances using registered providers.

    Resolves provider implementations and retrieves their required
    authentication credentials through the keyring.
    """

    def __init__(self, keyring: Keyring) -> None:
        self.keyring = keyring
        self.providers: dict[str, type[BaseProvider]] = {}

    def register(self, cls: type[BaseProvider], *, name: str | None = None) -> None:
        """Register a provider implementation.

        Args:
            cls (type[BaseProvider]): Provider class to register.
            name (str | None): Optional registration name overriding
                the provider's declared name. Defaults to None.
        """
        name = name if name is not None else cls.provider_name

        if not name or not name.strip():
            raise ProviderNotFound(
                "A provider name is required; either implement it via cls.provider_name or provide it in the arguments"
            )

        self.providers[name.lower()] = cls

    def create(self, provider: str, model: str, base_url: str) -> Model:
        """Construct a configured model using a registered provider.

        Args:
            provider (str): Name of the registered inference provider.
            model (str): Model identifier to use for inference.
            base_url (str): API endpoint base URL.

        Returns:
            Model: Configured model instance.

        Raises:
            ProviderNotFound: If the requested provider is not registered.
            MissingCredential: If required authentication credentials are unavailable.
        """
        provider = provider.lower()

        if provider not in self.providers:
            raise ProviderNotFound(
                f"Provider {provider} is invalid or is not registered"
            )

        provider_class = self.providers.get(provider)
        if provider_class is None:
            raise ProviderNotFound(provider)

        api_key = self.keyring.get(provider)

        if not api_key:
            raise MissingCredential(f"Missing API key for {provider}")

        return Model(
            provider=provider_class(api_key=api_key, base_url=base_url), model=model
        )
