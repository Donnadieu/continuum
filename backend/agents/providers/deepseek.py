"""DeepSeek LLM provider implementation.

DeepSeek uses an OpenAI-compatible API, so we use the AsyncOpenAI
client with a custom base_url.
"""

from typing import Any, AsyncIterator, Dict, List, Optional

from openai import AsyncOpenAI

from backend.agents.llm_provider import LLMProvider, LLMProviderError


class DeepSeekProvider(LLMProvider):
    """DeepSeek API provider for LLM operations.

    Uses the OpenAI async client with DeepSeek's base URL for chat completions.
    Supports optional embedding fallback to another provider (e.g., OpenAI).
    """

    def __init__(
        self,
        api_key: str,
        model: str = "deepseek-chat",
        embedding_model: str = "",
        base_url: str = "https://api.deepseek.com",
        embedding_fallback_provider: Optional[LLMProvider] = None,
    ) -> None:
        """Initialize the DeepSeek provider.

        Args:
            api_key: DeepSeek API key.
            model: Model to use for chat completions.
            embedding_model: Model to use for embeddings. If empty, uses fallback.
            base_url: DeepSeek API base URL.
            embedding_fallback_provider: Optional fallback provider for embeddings.

        Raises:
            LLMProviderError: If API key is not provided.
        """
        if not api_key:
            raise LLMProviderError(
                "DeepSeek API key is required. Set DEEPSEEK_API_KEY environment variable."
            )

        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self._model = model
        self._embedding_model = embedding_model
        self._embedding_fallback_provider = embedding_fallback_provider

    def _build_messages(
        self, prompt: str, system_prompt: Optional[str] = None
    ) -> list[dict[str, str]]:
        """Build the messages list for a chat completion request.

        Args:
            prompt: The user prompt.
            system_prompt: Optional system prompt to set context.

        Returns:
            List of message dictionaries for the API request.
        """
        messages: list[dict[str, str]] = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        return messages

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion using DeepSeek API.

        Args:
            prompt: The user prompt to generate a response for.
            system_prompt: Optional system prompt to set context.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens in the response.

        Returns:
            The generated text response.

        Raises:
            LLMProviderError: If the API call fails.
        """
        messages = self._build_messages(prompt, system_prompt)

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            content = response.choices[0].message.content
            if content is None:
                raise LLMProviderError("DeepSeek returned empty response")

            return content

        except Exception as e:
            if isinstance(e, LLMProviderError):
                raise
            raise LLMProviderError(f"DeepSeek API error: {e}") from e

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion using DeepSeek API.

        Args:
            prompt: The user prompt to generate a response for.
            system_prompt: Optional system prompt to set context.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens in the response.

        Yields:
            Text chunks as they are generated.

        Raises:
            LLMProviderError: If the API call fails.
        """
        messages = self._build_messages(prompt, system_prompt)

        try:
            stream = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            if isinstance(e, LLMProviderError):
                raise
            raise LLMProviderError(f"DeepSeek streaming error: {e}") from e

    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        try:
            stream = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            if isinstance(e, LLMProviderError):
                raise
            raise LLMProviderError(f"DeepSeek chat_stream error: {e}") from e

    async def embed(self, text: str) -> List[float]:
        """Generate embeddings using DeepSeek or fallback provider.

        If DEEPSEEK_EMBEDDING_MODEL is set, uses DeepSeek for embeddings.
        Otherwise, delegates to the fallback provider if configured.

        Args:
            text: The text to generate embeddings for.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            LLMProviderError: If embedding generation fails or no provider available.
        """
        if not text.strip():
            raise LLMProviderError("Cannot generate embeddings for empty text")

        # If DeepSeek embedding model is configured, use it
        if self._embedding_model:
            try:
                response = await self._client.embeddings.create(
                    model=self._embedding_model,
                    input=text,
                )
                return response.data[0].embedding

            except Exception as e:
                if isinstance(e, LLMProviderError):
                    raise
                raise LLMProviderError(f"DeepSeek embedding error: {e}") from e

        # Fall back to the fallback provider if available
        if self._embedding_fallback_provider:
            return await self._embedding_fallback_provider.embed(text)

        # No embedding option available
        raise LLMProviderError(
            "No embedding provider configured. Set DEEPSEEK_EMBEDDING_MODEL "
            "or configure OPENAI_API_KEY for embedding fallback."
        )
