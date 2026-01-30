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


class TestDeepSeekProvider:
    """Tests for DeepSeekProvider."""

    @pytest.fixture
    def provider(self):
        """Create a DeepSeekProvider instance."""
        from backend.agents.providers.deepseek import DeepSeekProvider

        return DeepSeekProvider(
            api_key="test-deepseek-key",
            model="deepseek-chat",
            embedding_model="deepseek-embedding",
            base_url="https://api.deepseek.com",
        )

    @pytest.fixture
    def provider_no_embedding(self):
        """Create a DeepSeekProvider without embedding model."""
        from backend.agents.providers.deepseek import DeepSeekProvider

        return DeepSeekProvider(
            api_key="test-deepseek-key",
            model="deepseek-chat",
            embedding_model="",
            base_url="https://api.deepseek.com",
        )

    def test_init_success(self):
        """Test successful initialization with valid API key."""
        from backend.agents.providers.deepseek import DeepSeekProvider

        provider = DeepSeekProvider(api_key="test-key")
        assert provider._model == "deepseek-chat"
        assert provider._embedding_model == ""

    def test_init_no_api_key_error(self):
        """Test that missing API key raises error."""
        from backend.agents.providers.deepseek import DeepSeekProvider

        with pytest.raises(LLMProviderError, match="API key is required"):
            DeepSeekProvider(api_key="")

    @pytest.mark.asyncio
    async def test_generate_success(self, provider):
        """Test successful text generation."""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="Hello from DeepSeek!"))
        ]

        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            result = await provider.generate("Say hello")

            assert result == "Hello from DeepSeek!"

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

            with pytest.raises(LLMProviderError, match="DeepSeek API error"):
                await provider.generate("Say hello")

    @pytest.mark.asyncio
    async def test_generate_stream_success(self, provider):
        """Test successful streaming generation."""
        # Create mock chunks
        mock_chunk1 = MagicMock()
        mock_chunk1.choices = [MagicMock(delta=MagicMock(content="Hello"))]
        mock_chunk2 = MagicMock()
        mock_chunk2.choices = [MagicMock(delta=MagicMock(content=" world"))]
        mock_chunk3 = MagicMock()
        mock_chunk3.choices = [MagicMock(delta=MagicMock(content="!"))]

        async def mock_stream():
            for chunk in [mock_chunk1, mock_chunk2, mock_chunk3]:
                yield chunk

        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_stream()

            chunks = []
            async for chunk in provider.generate_stream("Say hello"):
                chunks.append(chunk)

            assert chunks == ["Hello", " world", "!"]

    @pytest.mark.asyncio
    async def test_generate_stream_api_error(self, provider):
        """Test streaming API error handling."""
        with patch.object(
            provider._client.chat.completions, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.side_effect = Exception("Stream error")

            with pytest.raises(LLMProviderError, match="DeepSeek streaming error"):
                async for _ in provider.generate_stream("Say hello"):
                    pass

    @pytest.mark.asyncio
    async def test_embed_with_deepseek_model(self, provider):
        """Test embedding with DeepSeek embedding model configured."""
        mock_embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
        mock_response = MagicMock()
        mock_response.data = [MagicMock(embedding=mock_embedding)]

        with patch.object(
            provider._client.embeddings, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.return_value = mock_response

            result = await provider.embed("Hello world")

            assert result == mock_embedding
            mock_create.assert_called_once_with(
                model="deepseek-embedding", input="Hello world"
            )

    @pytest.mark.asyncio
    async def test_embed_fallback_to_openai(self, provider_no_embedding):
        """Test embedding fallback to OpenAI when no DeepSeek embedding model."""
        from backend.agents.providers.openai import OpenAIProvider

        mock_fallback = MagicMock(spec=OpenAIProvider)
        mock_fallback.embed = AsyncMock(return_value=[0.5, 0.6, 0.7])
        provider_no_embedding._embedding_fallback_provider = mock_fallback

        result = await provider_no_embedding.embed("Hello world")

        assert result == [0.5, 0.6, 0.7]
        mock_fallback.embed.assert_called_once_with("Hello world")

    @pytest.mark.asyncio
    async def test_embed_no_provider_error(self, provider_no_embedding):
        """Test error when no embedding option is available."""
        # No embedding model and no fallback provider
        with pytest.raises(LLMProviderError, match="No embedding provider configured"):
            await provider_no_embedding.embed("Hello world")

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
    async def test_embed_api_error(self, provider):
        """Test embedding API error handling."""
        with patch.object(
            provider._client.embeddings, "create", new_callable=AsyncMock
        ) as mock_create:
            mock_create.side_effect = Exception("Embedding model not found")

            with pytest.raises(LLMProviderError, match="DeepSeek embedding error"):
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

        with patch("backend.config.get_settings") as mock_settings:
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

        with patch("backend.config.get_settings") as mock_settings:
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

        with patch("backend.config.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "ollama"
            mock_settings.return_value.ollama_host = "http://localhost:11434"
            mock_settings.return_value.ollama_model = "llama3"
            mock_settings.return_value.ollama_embedding_model = "nomic-embed-text"

            # Call without specifying provider
            provider = get_llm_provider()

            assert isinstance(provider, OllamaProvider)

    def test_get_deepseek_provider(self):
        """Test getting DeepSeek provider."""
        from backend.agents.llm_provider import get_llm_provider
        from backend.agents.providers.deepseek import DeepSeekProvider

        with patch("backend.config.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "deepseek"
            mock_settings.return_value.deepseek_api_key = "test-deepseek-key"
            mock_settings.return_value.deepseek_model = "deepseek-chat"
            mock_settings.return_value.deepseek_embedding_model = "deepseek-embedding"
            mock_settings.return_value.deepseek_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_api_key = ""

            provider = get_llm_provider("deepseek")

            assert isinstance(provider, DeepSeekProvider)

    def test_get_deepseek_provider_with_openai_fallback(self):
        """Test getting DeepSeek provider with OpenAI embedding fallback."""
        from backend.agents.llm_provider import get_llm_provider
        from backend.agents.providers.deepseek import DeepSeekProvider

        with patch("backend.config.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "deepseek"
            mock_settings.return_value.deepseek_api_key = "test-deepseek-key"
            mock_settings.return_value.deepseek_model = "deepseek-chat"
            mock_settings.return_value.deepseek_embedding_model = ""  # No DeepSeek embedding
            mock_settings.return_value.deepseek_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_api_key = "test-openai-key"  # Has OpenAI key
            mock_settings.return_value.openai_model = "gpt-4"
            mock_settings.return_value.openai_embedding_model = "text-embedding-3-small"

            provider = get_llm_provider("deepseek")

            assert isinstance(provider, DeepSeekProvider)
            # Should have fallback provider configured
            assert provider._embedding_fallback_provider is not None


# Integration tests for DeepSeek - skip when API key not available
import os

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")


@pytest.mark.skipif(
    not DEEPSEEK_API_KEY,
    reason="DEEPSEEK_API_KEY not set - skipping DeepSeek integration tests",
)
class TestDeepSeekProviderIntegration:
    """Integration tests for DeepSeekProvider that call the real API.

    These tests are skipped when DEEPSEEK_API_KEY is not set.
    Set the environment variable to run these tests against the real DeepSeek API.
    """

    @pytest.fixture
    def provider(self):
        """Create a DeepSeekProvider with real API key."""
        from backend.agents.providers.deepseek import DeepSeekProvider

        return DeepSeekProvider(
            api_key=DEEPSEEK_API_KEY,
            model="deepseek-chat",
            embedding_model="",  # No embedding model - use fallback or skip
        )

    @pytest.mark.asyncio
    async def test_generate_real_api(self, provider):
        """Test real generate() call returns non-empty response."""
        response = await provider.generate(
            "Say 'Hello' and nothing else.",
            temperature=0.0,
            max_tokens=10,
        )

        assert response is not None
        assert len(response) > 0
        assert "Hello" in response or "hello" in response.lower()

    @pytest.mark.asyncio
    async def test_generate_stream_real_api(self, provider):
        """Test real generate_stream() yields content chunks."""
        chunks = []
        async for chunk in provider.generate_stream(
            "Count from 1 to 3.",
            temperature=0.0,
            max_tokens=20,
        ):
            chunks.append(chunk)

        assert len(chunks) > 0
        full_response = "".join(chunks)
        assert len(full_response) > 0
        # Should contain some numbers
        assert any(c.isdigit() for c in full_response)
