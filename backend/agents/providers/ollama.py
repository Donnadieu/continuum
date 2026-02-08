"""Ollama LLM provider implementation for local model inference."""

import json
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from backend.agents.llm_provider import LLMProvider, LLMProviderError


class OllamaProvider(LLMProvider):
    """Ollama provider for local LLM operations.

    Uses HTTP calls to communicate with a local Ollama server.
    """

    def __init__(
        self,
        host: str = "http://localhost:11434",
        model: str = "llama2",
        embedding_model: Optional[str] = None,
        timeout: float = 120.0,
    ) -> None:
        """Initialize the Ollama provider.

        Args:
            host: Ollama server URL.
            model: Model to use for chat completions.
            embedding_model: Model to use for embeddings (defaults to chat model).
            timeout: Request timeout in seconds.
        """
        self._host = host.rstrip("/")
        self._model = model
        self._embedding_model = embedding_model or model
        self._timeout = timeout

    async def check_health(self) -> bool:
        """Check if Ollama server is reachable and healthy.

        Returns:
            True if server is healthy, False otherwise.

        Raises:
            LLMProviderError: If server is not reachable.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self._host}/api/tags")
                response.raise_for_status()
        except httpx.ConnectError:
            raise LLMProviderError(
                f"Cannot connect to Ollama server at {self._host}. "
                "Make sure Ollama is running: ollama serve"
            )
        except httpx.HTTPStatusError as e:
            raise LLMProviderError(
                f"Ollama server error: {e.response.status_code}"
            ) from e
        except Exception as e:
            raise LLMProviderError(f"Ollama connection error: {e}") from e
        return True

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion using Ollama API.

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
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._host}/api/generate",
                    json=payload,
                )
                response.raise_for_status()

                data = response.json()
                result = data.get("response", "")

                if not result:
                    raise LLMProviderError("Ollama returned empty response")

                return result

        except httpx.ConnectError:
            raise LLMProviderError(
                f"Cannot connect to Ollama server at {self._host}. "
                "Make sure Ollama is running: ollama serve"
            )
        except httpx.HTTPStatusError as e:
            raise LLMProviderError(
                f"Ollama API error: {e.response.status_code} - {e.response.text}"
            ) from e
        except LLMProviderError:
            raise
        except Exception as e:
            raise LLMProviderError(f"Ollama generation error: {e}") from e

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion using Ollama API.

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
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self._host}/api/generate",
                    json=payload,
                ) as response:
                    response.raise_for_status()

                    async for line in response.aiter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                if "response" in data:
                                    yield data["response"]
                                if data.get("done", False):
                                    break
                            except json.JSONDecodeError:
                                continue

        except httpx.ConnectError:
            raise LLMProviderError(
                f"Cannot connect to Ollama server at {self._host}. "
                "Make sure Ollama is running: ollama serve"
            )
        except httpx.HTTPStatusError as e:
            raise LLMProviderError(
                f"Ollama streaming error: {e.response.status_code}"
            ) from e
        except LLMProviderError:
            raise
        except Exception as e:
            raise LLMProviderError(f"Ollama streaming error: {e}") from e

    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self._host}/api/chat",
                    json=payload,
                ) as response:
                    response.raise_for_status()

                    async for line in response.aiter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                msg = data.get("message", {})
                                if msg.get("content"):
                                    yield msg["content"]
                                if data.get("done", False):
                                    break
                            except json.JSONDecodeError:
                                continue

        except httpx.ConnectError:
            raise LLMProviderError(
                f"Cannot connect to Ollama server at {self._host}. "
                "Make sure Ollama is running: ollama serve"
            )
        except httpx.HTTPStatusError as e:
            raise LLMProviderError(
                f"Ollama chat_stream error: {e.response.status_code}"
            ) from e
        except LLMProviderError:
            raise
        except Exception as e:
            raise LLMProviderError(f"Ollama chat_stream error: {e}") from e

    async def embed(self, text: str) -> List[float]:
        """Generate embeddings using Ollama API.

        Args:
            text: The text to generate embeddings for.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            LLMProviderError: If the API call fails.
        """
        if not text.strip():
            raise LLMProviderError("Cannot generate embeddings for empty text")

        payload = {
            "model": self._embedding_model,
            "input": text,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._host}/api/embed",
                    json=payload,
                )
                response.raise_for_status()

                data = response.json()
                # Ollama returns "embeddings" as an array of embedding vectors
                embeddings = data.get("embeddings", [])
                embedding = embeddings[0] if embeddings else []

                if not embedding:
                    raise LLMProviderError(
                        f"Ollama returned empty embedding. "
                        f"Make sure model '{self._embedding_model}' supports embeddings."
                    )

                return embedding

        except httpx.ConnectError:
            raise LLMProviderError(
                f"Cannot connect to Ollama server at {self._host}. "
                "Make sure Ollama is running: ollama serve"
            )
        except httpx.HTTPStatusError as e:
            raise LLMProviderError(
                f"Ollama embedding error: {e.response.status_code} - {e.response.text}"
            ) from e
        except LLMProviderError:
            raise
        except Exception as e:
            raise LLMProviderError(f"Ollama embedding error: {e}") from e
