"""Configuration management for application."""

from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM API Configuration (supports DeepSeek, OpenRouter, and other OpenAI-compatible APIs)
    openai_api_key: str = Field(..., description="API key for LLM provider", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="OpenAI-compatible API base URL",
        alias="OPENAI_BASE_URL",
    )
    model_name: str = Field(
        default="qwen/qwen3-coder:free",
        description="Model name to use. For OpenRouter: qwen/qwen3-coder:free, qwen/qwen3-coder:freedeepseek-coder, google/gemma-7b-it:free, etc. For DeepSeek: qwen/qwen3-coder:free, deepseek-coder",
        alias="MODEL_NAME",
    )

    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host", alias="HOST")
    port: int = Field(default=8000, ge=1, le=65535, description="Server port", alias="PORT")
    reload: bool = Field(default=True, description="Enable auto-reload", alias="RELOAD")

    # Output Configuration
    output_dir: str = Field(default="output", description="Output directory", alias="OUTPUT_DIR")

    # Agent Configuration
    context_limit: int = Field(
        ge=1, default=2000, description="Token limit for agent context", alias="CONTEXT_LIMIT"
    )
    temperature: float = Field(
        ge=0.0, le=2.0, default=0.7, description="LLM sampling temperature", alias="TEMPERATURE"
    )
    max_tokens: int = Field(
        ge=1, default=2000, description="Maximum tokens for LLM response", alias="MAX_TOKENS"
    )


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """
    Get application settings instance.

    Returns:
        Settings: Application settings
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
