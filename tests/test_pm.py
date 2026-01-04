"""Product Manager agent tests."""

import pytest
from unittest.mock import AsyncMock, patch

from src.agents.pm import ProductManagerAgent
from src.core.state import ProjectState, AgentMessage, AgentAction


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        mock_client = AsyncMock()
        return mock_client


@pytest.fixture
def pm_agent(mock_llm_client):
    """Create Product Manager agent."""
    return ProductManagerAgent(mock_llm_client)


def test_pm_role(pm_agent):
    """Test PM agent returns correct role."""
    assert pm_agent.get_role() == "pm"


def test_pm_system_prompt(pm_agent):
    """Test PM agent has appropriate system prompt."""
    prompt = pm_agent.get_system_prompt()
    assert "Product Manager" in prompt
    assert "clarify" in prompt
    assert "produce_prd" in prompt
    assert "PRD Structure" in prompt


def test_pm_context_limit(pm_agent):
    """Test PM agent has correct context limit."""
    assert pm_agent.context_limit == 2000


@pytest.mark.asyncio
async def test_pm_clarifies_on_unclear_requirement(pm_agent, mock_llm_client):
    """Test PM requests clarification for unclear requirements."""
    state = ProjectState(
        session_id="test",
        requirement="I need an app",
    )

    response_dict = {
        "thought": "The requirement is too vague",
        "action": "clarify",
        "content": "I need more information",
        "questions": ["What kind of app?", "What features do you need?"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("I need an app", state, [])

    assert action.action == "clarify"
    assert len(action.questions) > 0
    assert action.content == "I need more information"


@pytest.mark.asyncio
async def test_pm_produces_prd_on_clear_requirement(pm_agent, mock_llm_client):
    """Test PM produces PRD when requirements are clear."""
    state = ProjectState(
        session_id="test",
        requirement="Build a REST API for task management with CRUD operations",
    )

    prd_content = """# PRD: Task Management API

## Objectives
Build a RESTful API for managing tasks with full CRUD operations.

## Features
- Create tasks with title and description
- Read/retrieve individual tasks
- Update task details
- Delete tasks
- List all tasks with pagination

## Constraints
- Must use FastAPI
- Support JSON responses
- Include error handling

## Success Criteria
- All CRUD endpoints functional
- Tests pass with >80% coverage
"""

    response_dict = {
        "thought": "Requirements are clear enough to produce PRD",
        "action": "produce_prd",
        "content": prd_content,
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("Build a REST API for task management", state, [])

    assert action.action == "produce_prd"
    assert "PRD" in action.content
    assert "Objectives" in action.content


@pytest.mark.asyncio
async def test_pm_includes_conversation_history(pm_agent, mock_llm_client):
    """Test PM includes conversation history in context."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
    )

    history = [
        AgentMessage(
            agent="user",
            role="user",
            content="I need an API",
        ),
        AgentMessage(
            agent="pm",
            role="assistant",
            content="What features do you need?",
        ),
        AgentMessage(
            agent="user",
            role="user",
            content="CRUD operations for tasks",
        ),
    ]

    response_dict = {
        "thought": "User clarified features",
        "action": "produce_prd",
        "content": "PRD document...",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("User clarified features", state, history)

    mock_llm_client.structured_completion.assert_called_once()
    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]

    assert len(messages) > 0


@pytest.mark.asyncio
async def test_pm_handles_context_compression(pm_agent, mock_llm_client):
    """Test PM compresses context when history is too long."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
    )

    long_history = [
        AgentMessage(
            agent="user",
            role="user",
            content=f"Message {i}" * 50,
        )
        for i in range(100)
    ]

    response_dict = {
        "thought": "Compressed context",
        "action": "produce_prd",
        "content": "PRD document...",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("Process with long history", state, long_history)

    assert action.action == "produce_prd"


@pytest.mark.asyncio
async def test_pm_action_with_optional_fields(pm_agent, mock_llm_client):
    """Test PM handles LLM response with optional fields."""
    state = ProjectState(session_id="test", requirement="Build API")

    response_dict = {
        "thought": "Minimal response",
        "action": "clarify",
        "content": "Need clarification",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("Test", state, [])

    assert action.action == "clarify"
    assert action.content == "Need clarification"
    assert len(action.questions) == 0
    assert action.target_agent is None


@pytest.mark.asyncio
async def test_pm_uses_structured_completion(pm_agent, mock_llm_client):
    """Test PM uses structured completion for reliable parsing."""
    state = ProjectState(session_id="test", requirement="Build API")

    response_dict = {
        "thought": "Structured response",
        "action": "produce_prd",
        "content": "PRD content",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await pm_agent.process("Test", state, [])

    mock_llm_client.structured_completion.assert_called_once()
    assert action.action == "produce_prd"


@pytest.mark.asyncio
async def test_pm_builds_context_correctly(pm_agent, mock_llm_client):
    """Test PM builds context with proper sections."""
    state = ProjectState(
        session_id="test",
        requirement="Build a task management API",
    )

    response_dict = {
        "thought": "Context built correctly",
        "action": "produce_prd",
        "content": "PRD",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    await pm_agent.process("Build API", state, [])

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<system>" in context
    assert "<task>" in context
    assert "<state>" in context
    assert "requirement" in context
