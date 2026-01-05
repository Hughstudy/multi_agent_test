"""LLM client tests."""

import pytest
from unittest.mock import AsyncMock, patch
from src.llm.client import LLMClient
from src.core.exceptions import LLMError
from src.core.retry import RetryManager


@pytest.fixture(autouse=True)
def reset_circuit_breakers():
    """Reset circuit breakers between tests."""
    RetryManager.reset_circuit_breaker("llm:chat")
    RetryManager.reset_circuit_breaker("llm:structured")
    yield
    RetryManager.reset_circuit_breaker("llm:chat")
    RetryManager.reset_circuit_breaker("llm:structured")


@pytest.fixture
def mock_openai_client():
    """Create mock OpenAI client."""
    with patch("src.llm.client.AsyncOpenAI") as mock:
        yield mock


@pytest.fixture
def llm_client(mock_openai_client):
    """Create LLM client with mocked OpenAI client."""
    return LLMClient()


def mock_response_with_content(content: str):
    """Create a mock response with specified content."""
    mock_resp = AsyncMock()
    mock_resp.choices = [type("Choice", (), {"message": type("Message", (), {"content": content})})]
    return mock_resp


@pytest.mark.asyncio
async def test_chat_completion_success(mock_openai_client):
    """Test successful chat completion."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content("Test response")
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.chat_completion(messages)

    assert result == "Test response"


@pytest.mark.asyncio
async def test_chat_completion_with_custom_params(mock_openai_client):
    """Test chat completion with custom temperature and max_tokens."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content("Response")
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.chat_completion(messages, temperature=0.5, max_tokens=1000)

    assert result == "Response"
    call_kwargs = mock_openai_client.return_value.chat.completions.create.call_args[1]
    assert call_kwargs["temperature"] == 0.5
    assert call_kwargs["max_tokens"] == 1000


@pytest.mark.asyncio
async def test_chat_completion_retry_on_failure(mock_openai_client):
    """Test chat completion retries on transient failure."""
    call_count = 0

    async def fail_once_then_succeed(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise Exception("Temporary error")
        return mock_response_with_content("Success after retry")

    mock_openai_client.return_value.chat.completions.create = fail_once_then_succeed

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.chat_completion(messages)

    assert result == "Success after retry"
    assert call_count == 2


@pytest.mark.asyncio
async def test_chat_completion_error_after_retries(mock_openai_client):
    """Test chat completion raises error after max retries."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        side_effect=LLMError("Persistent API Error", agent="llm")
    )

    client = LLMClient(max_retries=2)
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError):
        await client.chat_completion(messages)

    # Should retry 2 times before failing
    assert mock_openai_client.return_value.chat.completions.create.call_count == 2


@pytest.mark.asyncio
async def test_chat_completion_empty_response(mock_openai_client):
    """Test chat completion handles empty response."""
    mock_empty_response = AsyncMock()
    mock_empty_response.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": None})})
    ]
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_empty_response
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError) as exc_info:
        await client.chat_completion(messages)

    assert "empty response" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_structured_completion_success(mock_openai_client):
    """Test successful structured completion."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content('{"key": "value"}')
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.structured_completion(messages)

    assert result == {"key": "value"}


@pytest.mark.asyncio
async def test_structured_completion_with_markdown_json(mock_openai_client):
    """Test structured completion extracts JSON from markdown."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content('```json\n{"key": "value"}\n```')
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    result = await client.structured_completion(messages)

    assert result == {"key": "value"}


@pytest.mark.asyncio
async def test_structured_completion_invalid_json(mock_openai_client):
    """Test structured completion raises error on invalid JSON after retries."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content("invalid json")
    )

    client = LLMClient(max_retries=2)
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError) as exc_info:
        await client.structured_completion(messages)

    # Should have retried and failed with JSON parsing error
    assert "Failed to parse JSON" in str(exc_info.value) or "after 2 attempts" in str(exc_info.value)


@pytest.mark.asyncio
async def test_structured_completion_validates_dict_response(mock_openai_client):
    """Test structured completion validates that response is a dict."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content('["array", "response"]')
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]

    with pytest.raises(LLMError) as exc_info:
        await client.structured_completion(messages)

    assert "non-dict" in str(exc_info.value)


@pytest.mark.asyncio
async def test_structured_completion_with_schema_validation(mock_openai_client):
    """Test structured completion validates required fields from schema."""
    mock_openai_client.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response_with_content('{"action": "test"}')
    )

    client = LLMClient()
    messages = [{"role": "user", "content": "Test"}]
    schema = {"required": ["action", "content"]}

    with pytest.raises(LLMError) as exc_info:
        await client.structured_completion(messages, response_schema=schema)

    assert "missing required fields" in str(exc_info.value)
