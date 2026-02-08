"""Application configuration using Pydantic Settings."""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Continuum"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    enable_background_workers: bool = Field(
        default=True,
        description="Enable background workers and task scheduler"
    )

    # Server
    host: str = "0.0.0.0"
    port: int = Field(default=80, description="Server port (defaults to 80 for production)")

    # Supabase
    supabase_url: str = Field(default="", description="Supabase project URL")
    supabase_anon_key: str = Field(default="", description="Supabase anonymous key")
    supabase_service_role_key: str = Field(default="", description="Supabase service role key")
    database_url: str = Field(default="", description="Direct PostgreSQL connection URL")

    # Google OAuth (optional for development)
    google_client_id: str = Field(default="", description="Google OAuth client ID")
    google_client_secret: str = Field(default="", description="Google OAuth client secret")
    google_redirect_uri: str = "http://localhost:8000/api/v1/integrations/google/callback"

    # LLM Provider
    llm_provider: str = Field(
        default="openai",
        description="LLM provider to use: 'openai', 'ollama', or 'deepseek'"
    )

    # OpenAI
    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_model: str = "gpt-4-turbo-preview"
    openai_embedding_model: str = "text-embedding-3-small"

    # Ollama (local LLM)
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Ollama server URL"
    )
    ollama_model: str = Field(
        default="llama3",
        description="Ollama model for chat completions"
    )
    ollama_embedding_model: str = Field(
        default="nomic-embed-text",
        description="Ollama model for embeddings"
    )

    # DeepSeek
    deepseek_api_key: str = Field(
        default="",
        description="DeepSeek API key"
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="DeepSeek API base URL"
    )
    deepseek_model: str = Field(
        default="deepseek-chat",
        description="DeepSeek model for chat completions"
    )
    deepseek_embedding_model: str = Field(
        default="",
        description="DeepSeek model for embeddings (empty to use OpenAI fallback)"
    )

    # Security
    encryption_key: str = Field(
        ...,
        description="Fernet encryption key for tokens. REQUIRED. Generate with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
    )
    jwt_secret: str = Field(default="", description="JWT secret (Supabase handles this)")
    jwt_algorithm: str = "HS256"

    @field_validator("encryption_key")
    @classmethod
    def validate_encryption_key(cls, v: str) -> str:
        """Validate encryption key is properly formatted."""
        if not v or v == "your-fernet-encryption-key":
            raise ValueError(
                "ENCRYPTION_KEY environment variable is required and must be set to a valid Fernet key.\n"
                "Generate one with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'\n"
                "Then add it to your .env file: ENCRYPTION_KEY=your-generated-key"
            )
        return v

    # Frontend
    frontend_url: str = "http://localhost:5000"

    # CORS Configuration
    # Default cors_origins are restrictive (localhost only).
    # For Replit development, add wildcard patterns via environment variable:
    #   CORS_ORIGINS='["http://localhost:5000", "http://localhost:8000", "https://*.replit.dev", "https://*.repl.co"]'
    # For production, set CORS_ORIGINS_PRODUCTION to your specific frontend domain(s).
    cors_origins: list[str] = [
        "http://localhost:5000",
        "http://localhost:8000",
    ]
    # Production CORS origins (REQUIRED for production deployment)
    # Takes precedence when app_env == "production"
    # Example: CORS_ORIGINS_PRODUCTION='["https://your-domain.com"]'
    cors_origins_production: list[str] = Field(
        default=[],
        description="Explicit CORS origins for production. REQUIRED for production deployment. Set via CORS_ORIGINS_PRODUCTION env var."
    )

    # Chat
    chat_history_limit: int = Field(
        default=20,
        description="Max recent messages included as context in chat"
    )
    max_attachment_size_mb: int = Field(
        default=10,
        description="Maximum file attachment size in MB"
    )

    # Storage
    storage_provider: str = Field(
        default="supabase",
        description="Storage provider for canonical JSON files: 'supabase' or 's3'"
    )
    storage_bucket: str = Field(
        default="canonical",
        description="Storage bucket name for canonical JSON files"
    )

    # Neo4j Graph Database
    neo4j_uri: str | None = Field(
        default=None,
        description="Neo4j connection URI (bolt:// or neo4j://)"
    )
    neo4j_username: str = Field(
        default="neo4j",
        description="Neo4j database username"
    )
    neo4j_password: str | None = Field(
        default=None,
        description="Neo4j database password"
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        """Parse CORS origins from string or list."""
        if isinstance(v, str):
            import json

            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [origin.strip() for origin in v.split(",")]
        return v

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.app_env == "production"

    @property
    def effective_cors_origins(self) -> list[str]:
        """
        Get the effective CORS origins based on environment.

        In production, uses cors_origins_production if set (non-empty),
        otherwise falls back to cors_origins with a warning.
        """
        if self.is_production and self.cors_origins_production:
            return self.cors_origins_production
        return self.cors_origins


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
