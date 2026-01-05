"""Tests for LLM provider implementations."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.agents.llm_provider import LLMProviderError


class TestOllamaProvider:
    """Tests for OllamaProvider."""

    @pytest.fixture
    def provider(self):
        """Create an OllamaProvider instance."""
        from backend.agents.providers.ollama import OllamaProvider

        return OllamaProvider(
            host="http://localhost:11434",
            model="llama3",
            embedding_model="nomic-embed-text",
        )

    @pytest.mark.asyncio
    async def test_generate_success(self, provider):
        """Test successful text generation."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "Hello, world!"}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            result = await provider.generate("Say hello")

            assert result == "Hello, world!"

    @pytest.mark.asyncio
    async def test_generate_with_system_prompt(self, provider):
        """Test generation with system prompt."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": "I am helpful."}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = mock_client.return_value.__aenter__.return_value
            mock_instance.post = AsyncMock(return_value=mock_response)

            result = await provider.generate(
                "Who are you?", system_prompt="You are a helpful assistant."
            )

            assert result == "I am helpful."
            # Verify system prompt was included in payload
            call_args = mock_instance.post.call_args
            assert call_args[1]["json"]["system"] == "You are a helpful assistant."

    @pytest.mark.asyncio
    async def test_generate_empty_response_error(self, provider):
        """Test that empty response raises error."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": ""}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            with pytest.raises(LLMProviderError, match="empty response"):
                await provider.generate("Say hello")

    @pytest.mark.asyncio
    async def test_generate_connection_error(self, provider):
        """Test connection error handling."""
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                side_effect=httpx.ConnectError("Connection refused")
            )

            with pytest.raises(LLMProviderError, match="Cannot connect"):
                await provider.generate("Say hello")

    @pytest.mark.asyncio
    async def test_embed_success(self, provider):
        """Test successful embedding generation."""
        mock_embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
        mock_response = MagicMock()
        mock_response.status_code = 200
        # Ollama returns embeddings as an array
        mock_response.json.return_value = {"embeddings": [mock_embedding]}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = mock_client.return_value.__aenter__.return_value
            mock_instance.post = AsyncMock(return_value=mock_response)

            result = await provider.embed("Hello world")

            assert result == mock_embedding
            # Verify correct payload format (input, not prompt)
            call_args = mock_instance.post.call_args
            assert call_args[1]["json"]["input"] == "Hello world"

    @pytest.mark.asyncio
    async def test_embed_empty_text_error(self, provider):
        """Test that empty text raises error."""
        with pytest.raises(LLMProviderError, match="empty text"):
            await provider.embed("")

    @pytest.mark.asyncio
    async def test_embed_whitespace_only_error(self, provider):
        """Test that whitespace-only text raises error."""
        with pytest.raises(LLMProviderError, match="empty text"):
            await provider.embed("   ")

    @pytest.mark.asyncio
    async def test_embed_empty_embedding_error(self, provider):
        """Test that empty embedding response raises error."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        # Ollama returns embeddings as an array - empty array means no embeddings
        mock_response.json.return_value = {"embeddings": []}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            with pytest.raises(LLMProviderError, match="empty embedding"):
                await provider.embed("Hello world")

    @pytest.mark.asyncio
    async def test_check_health_success(self, provider):
        """Test successful health check."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )

            result = await provider.check_health()

            assert result is True

    @pytest.mark.asyncio
    async def test_check_health_connection_error(self, provider):
        """Test health check with connection error."""
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                side_effect=httpx.ConnectError("Connection refused")
            )

            with pytest.raises(LLMProviderError, match="Cannot connect"):
                await provider.check_health()


class TestOpenAIProvider:
    """Tests for OpenAIProvider."""

    @pytest.fixture
    def provider(self):
        """Create an OpenAIProvider instance with mocked client."""
        from backend.agents.providers.openai import OpenAIProvider

        return OpenAIProvider(
            api_key="test-api-key",
            model="gpt-4-turbo-preview",
            embedding_model="text-embedding-3-small",
        )

    def test_init_no_api_key_error(self):
        """Test that missing API key raises error."""
        from backend.agents.providers.openai import OpenAIProvider

        with pytest.raises(LLMProviderError, match="API key is required"):
            OpenAIProvider(api_key="")

    @pytest.mark.asyncio
    async def test_generate_success(self, provider):
        """Test successful text generation."""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="Hello from OpenAI!"))
        ]

        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            result = await provider.generate("Say hello")

            assert result == "Hello from OpenAI!"

    @pytest.mark.asyncio
    async def test_generate_with_system_prompt(self, provider):
        """Test generation with system prompt."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="I am helpful."))]

        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            result = await provider.generate(
                "Who are you?", system_prompt="You are a helpful assistant."
            )

            assert result == "I am helpful."
            # Verify messages included system prompt
            call_args = mock_create.call_args
            messages = call_args[1]["messages"]
            assert messages[0]["role"] == "system"
            assert messages[0]["content"] == "You are a helpful assistant."

    @pytest.mark.asyncio
    async def test_generate_empty_response_error(self, provider):
        """Test that None response raises error."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=None))]

        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            with pytest.raises(LLMProviderError, match="empty response"):
                await provider.generate("Say hello")

    @pytest.mark.asyncio
    async def test_generate_api_error(self, provider):
        """Test API error handling."""
        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.side_effect = Exception("API rate limit exceeded")

            with pytest.raises(LLMProviderError, match="OpenAI API error"):
                await provider.generate("Say hello")

    @pytest.mark.asyncio
    async def test_embed_success(self, provider):
        """Test successful embedding generation."""
        mock_embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
        mock_response = MagicMock()
        mock_response.data = [MagicMock(embedding=mock_embedding)]

        with patch.object(
            provider._client.embeddings, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            result = await provider.embed("Hello world")

            assert result == mock_embedding

    @pytest.mark.asyncio
    async def test_embed_empty_text_error(self, provider):
        """Test that empty text raises error."""
        with pytest.raises(LLMProviderError, match="empty text"):
            await provider.embed("")

    @pytest.mark.asyncio
    async def test_embed_api_error(self, provider):
        """Test embedding API error handling."""
        with patch.object(
            provider._client.embeddings, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.side_effect = Exception("Model not found")

            with pytest.raises(LLMProviderError, match="OpenAI embedding error"):
                await provider.embed("Hello world")


class TestGetLLMProvider:
    """Tests for get_llm_provider factory function."""

    def test_unsupported_provider_error(self):
        """Test that unsupported provider raises error."""
        from backend.agents.llm_provider import get_llm_provider

        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            get_llm_provider("unsupported_provider")

    def test_get_openai_provider(self):
        """Test getting OpenAI provider."""
        from backend.agents.llm_provider import get_llm_provider
        from backend.agents.providers.openai import OpenAIProvider

        with patch("backend.agents.llm_provider.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "openai"
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_model = "gpt-4"
            mock_settings.return_value.openai_embedding_model = "text-embedding-3-small"

            provider = get_llm_provider("openai")

            assert isinstance(provider, OpenAIProvider)

    def test_get_ollama_provider(self):
        """Test getting Ollama provider."""
        from backend.agents.llm_provider import get_llm_provider
        from backend.agents.providers.ollama import OllamaProvider

        with patch("backend.agents.llm_provider.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "ollama"
            mock_settings.return_value.ollama_host = "http://localhost:11434"
            mock_settings.return_value.ollama_model = "llama3"
            mock_settings.return_value.ollama_embedding_model = "nomic-embed-text"

            provider = get_llm_provider("ollama")

            assert isinstance(provider, OllamaProvider)

    def test_uses_settings_default(self):
        """Test that factory uses settings default when no provider specified."""
        from backend.agents.llm_provider import get_llm_provider
        from backend.agents.providers.ollama import OllamaProvider

        with patch("backend.agents.llm_provider.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "ollama"
            mock_settings.return_value.ollama_host = "http://localhost:11434"
            mock_settings.return_value.ollama_model = "llama3"
            mock_settings.return_value.ollama_embedding_model = "nomic-embed-text"

            # Call without specifying provider
            provider = get_llm_provider()

            assert isinstance(provider, OllamaProvider)
