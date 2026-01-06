"""Configuration tests."""

import os
import pytest
from pydantic import ValidationError

from src.config import Settings, get_settings


@pytest.fixture(autouse=True)
def clean_env():
    """Clean environment variables before each test."""
    keys_to_remove = [
        "OPENAI_API_KEY",
        "OPENAI_BASE_URL",
        "MODEL_NAME",
        "HOST",
        "PORT",
        "RELOAD",
        "OUTPUT_DIR",
        "CONTEXT_LIMIT",
        "TEMPERATURE",
        "MAX_TOKENS",
    ]
    original_values = {}
    for key in keys_to_remove:
        if key in os.environ:
            original_values[key] = os.environ[key]
            del os.environ[key]

    yield

    # Restore original values
    for key, value in original_values.items():
        os.environ[key] = value


def test_settings_from_env():
    """Test loading settings from environment variables."""
    os.environ["OPENAI_API_KEY"] = "test-key"
    os.environ["OPENAI_BASE_URL"] = "https://test.com"
    os.environ["MODEL_NAME"] = "test-model"
    os.environ["HOST"] = "127.0.0.1"
    os.environ["PORT"] = "9000"

    settings = Settings()
    assert settings.openai_api_key == "test-key"
    assert settings.openai_base_url == "https://test.com"
    assert settings.model_name == "test-model"
    assert settings.host == "127.0.0.1"
    assert settings.port == 9000


def test_settings_defaults():
    """Test default values."""
    os.environ["OPENAI_API_KEY"] = "test-key"
    settings = Settings()

    assert settings.openai_base_url == "https://openrouter.ai/api/v1"
    assert settings.model_name == "qwen/qwen3-coder:free"
    assert settings.host == "0.0.0.0"
    assert settings.port == 8000
    assert settings.reload is True
    assert settings.output_dir == "output"
    assert settings.context_limit == 2000
    assert settings.temperature == 0.7
    assert settings.max_tokens == 2000


def test_port_validation_from_env():
    """Test port validation when loading from environment."""
    os.environ["OPENAI_API_KEY"] = "test-key"

    # Valid ports from environment
    os.environ["PORT"] = "9000"
    assert Settings().port == 9000

    # Invalid port from environment raises ValidationError
    os.environ["PORT"] = "0"
    with pytest.raises(ValidationError):
        Settings()


def test_temperature_validation_from_env():
    """Test temperature validation when loading from environment."""
    os.environ["OPENAI_API_KEY"] = "test-key"

    # Valid temperatures from environment
    os.environ["TEMPERATURE"] = "1.5"
    assert Settings().temperature == 1.5

    # Invalid temperature from environment raises ValidationError
    os.environ["TEMPERATURE"] = "3.0"
    with pytest.raises(ValidationError):
        Settings()


def test_positive_int_validation_from_env():
    """Test positive integer validation when loading from environment."""
    os.environ["OPENAI_API_KEY"] = "test-key"

    # Valid values from environment
    os.environ["CONTEXT_LIMIT"] = "1500"
    assert Settings().context_limit == 1500

    # Invalid value from environment raises ValidationError
    os.environ["CONTEXT_LIMIT"] = "0"
    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_singleton():
    """Test that get_settings returns singleton instance."""
    os.environ["OPENAI_API_KEY"] = "test-key"
    settings1 = get_settings()
    settings2 = get_settings()
    assert settings1 is settings2
