"""Abstract base class for LLM providers with factory function."""

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional


class LLMProvider(ABC):
    """Abstract base class for LLM providers.

    Defines the interface for generating completions and embeddings
    that all provider implementations must follow.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion for the given prompt.

        Args:
            prompt: The user prompt to generate a response for.
            system_prompt: Optional system prompt to set context.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens in the response.

        Returns:
            The generated text response.

        Raises:
            LLMProviderError: If generation fails.
        """
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion for the given prompt.

        Args:
            prompt: The user prompt to generate a response for.
            system_prompt: Optional system prompt to set context.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens in the response.

        Yields:
            Text chunks as they are generated.

        Raises:
            LLMProviderError: If generation fails.
        """
        pass

    @abstractmethod
    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion from a messages array (multi-turn conversation).

        Args:
            messages: List of message dicts with 'role' and 'content' keys.
                      Roles: 'system', 'user', 'assistant'.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens in the response.

        Yields:
            Text chunks as they are generated.

        Raises:
            LLMProviderError: If generation fails.
        """
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Generate embeddings for the given text.

        Args:
            text: The text to generate embeddings for.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            LLMProviderError: If embedding generation fails.
        """
        pass


class LLMProviderError(Exception):
    """Base exception for LLM provider errors."""

    pass


def get_llm_provider(provider: Optional[str] = None) -> LLMProvider:
    """Factory to get configured LLM provider.

    Args:
        provider: Optional provider name override. If not specified,
                  uses the configured default from settings.
                  Supported values: "openai", "ollama", "deepseek"

    Returns:
        An instance of the appropriate LLMProvider implementation.

    Raises:
        ValueError: If the specified provider is not supported.
        LLMProviderError: If provider initialization fails.
    """
    from backend.config import get_settings

    settings = get_settings()

    # Use provided value or fall back to settings
    provider_name = provider or settings.llm_provider

    if provider_name == "openai":
        from backend.agents.providers.openai import OpenAIProvider

        return OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            embedding_model=settings.openai_embedding_model,
        )
    elif provider_name == "ollama":
        from backend.agents.providers.ollama import OllamaProvider

        return OllamaProvider(
            host=settings.ollama_host,
            model=settings.ollama_model,
            embedding_model=settings.ollama_embedding_model,
        )
    elif provider_name == "deepseek":
        from backend.agents.providers.deepseek import DeepSeekProvider
        from backend.agents.providers.openai import OpenAIProvider

        # Create OpenAI fallback provider for embeddings if:
        # - DeepSeek embedding model is not configured
        # - OpenAI API key is available
        embedding_fallback: Optional[LLMProvider] = None
        if not settings.deepseek_embedding_model and settings.openai_api_key:
            embedding_fallback = OpenAIProvider(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                embedding_model=settings.openai_embedding_model,
            )

        return DeepSeekProvider(
            api_key=settings.deepseek_api_key,
            model=settings.deepseek_model,
            embedding_model=settings.deepseek_embedding_model,
            base_url=settings.deepseek_base_url,
            embedding_fallback_provider=embedding_fallback,
        )
    else:
        raise ValueError(
            f"Unsupported LLM provider: {provider_name}. "
            f"Supported providers: openai, ollama, deepseek"
        )
