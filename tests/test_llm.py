"""LLM client tests."""

import pytest
from unittest.mock import AsyncMock, patch
from src.llm.client import LLMClient
from src.core.exceptions import LLMError


@pytest.fixture
def mock_openai_client():
    """Create mock OpenAI client."""
    with patch("src.llm.client.AsyncOpenAI") as mock:
        yield mock


@pytest.mark.asyncio
async def test_chat_completion_success(mock_openai_client):
    """Test successful chat completion."""
    mock_response = AsyncMock()
    mock_response.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": "Test response"})})
    ]
    mock_openai_client.return_value.chat.completions.create = AsyncMock(return_value=mock_response)

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.chat_completion(messages)

    assert result == "Test response"
    mock_openai_client.return_value.chat.completions.create.assert_called_once()


@pytest.mark.asyncio
async def test_chat_completion_with_custom_params(mock_openai_client):
    """Test chat completion with custom temperature and max_tokens."""
    mock_response = AsyncMock()
    mock_response.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": "Response"})})
    ]
    mock_openai_client.return_value.chat.completions.create = AsyncMock(return_value=mock_response)

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.chat_completion(messages, temperature=0.5, max_tokens=1000)

    assert result == "Response"
    call_kwargs = mock_openai_client.return_value.chat.completions.create.call_args[1]
    assert call_kwargs["temperature"] == 0.5
    assert call_kwargs["max_tokens"] == 1000


@pytest.mark.asyncio
async def test_chat_completion_error(mock_openai_client):
    """Test chat completion with API error."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        side_effect=Exception("API Error")
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError):
        await client.chat_completion(messages)


@pytest.mark.asyncio
async def test_structured_completion_success(mock_openai_client):
    """Test successful structured completion."""
    mock_response = AsyncMock()
    mock_response.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": '{"key": "value"}'})})
    ]
    mock_openai_client.return_value.chat.completions.create = AsyncMock(return_value=mock_response)

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.structured_completion(messages)

    assert result == {"key": "value"}
    mock_openai_client.return_value.chat.completions.create.assert_called_once()


@pytest.mark.asyncio
async def test_structured_completion_invalid_json(mock_openai_client):
    """Test structured completion with invalid JSON response."""
    mock_response = AsyncMock()
    mock_response.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": "invalid json"})})
    ]
    mock_openai_client.return_value.chat.completions.create = AsyncMock(return_value=mock_response)

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError):
        await client.structured_completion(messages)
