"""OpenAI LLM provider implementation."""

from typing import Any, AsyncIterator, Dict, List, Optional

from openai import AsyncOpenAI

from backend.agents.llm_provider import LLMProvider, LLMProviderError


class OpenAIProvider(LLMProvider):
    """OpenAI API provider for LLM operations.

    Uses the OpenAI async client for chat completions and embeddings.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4-turbo-preview",
        embedding_model: str = "text-embedding-3-small",
    ) -> None:
        """Initialize the OpenAI provider.

        Args:
            api_key: OpenAI API key.
            model: Model to use for chat completions.
            embedding_model: Model to use for embeddings.

        Raises:
            LLMProviderError: If API key is not provided.
        """
        if not api_key:
            raise LLMProviderError(
                "OpenAI API key is required. Set OPENAI_API_KEY environment variable."
            )

        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._embedding_model = embedding_model

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion using OpenAI API.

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
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            content = response.choices[0].message.content
            if content is None:
                raise LLMProviderError("OpenAI returned empty response")

            return content

        except Exception as e:
            if isinstance(e, LLMProviderError):
                raise
            raise LLMProviderError(f"OpenAI API error: {e}") from e

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion using OpenAI API.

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
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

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
            raise LLMProviderError(f"OpenAI streaming error: {e}") from e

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
            raise LLMProviderError(f"OpenAI chat_stream error: {e}") from e

    async def embed(self, text: str) -> List[float]:
        """Generate embeddings using OpenAI API.

        Args:
            text: The text to generate embeddings for.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            LLMProviderError: If the API call fails.
        """
        if not text.strip():
            raise LLMProviderError("Cannot generate embeddings for empty text")

        try:
            response = await self._client.embeddings.create(
                model=self._embedding_model,
                input=text,
            )

            return response.data[0].embedding

        except Exception as e:
            if isinstance(e, LLMProviderError):
                raise
            raise LLMProviderError(f"OpenAI embedding error: {e}") from e
