"""Technical Manager agent tests."""

import pytest
from unittest.mock import AsyncMock, patch

from src.agents.manager import TechnicalManagerAgent
from src.core.state import ProjectState, AgentMessage, AgentAction


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        mock_client = AsyncMock()
        return mock_client


@pytest.fixture
def manager_agent(mock_llm_client):
    """Create Technical Manager agent."""
    return TechnicalManagerAgent(mock_llm_client)


def test_manager_role(manager_agent):
    """Test Manager agent returns correct role."""
    assert manager_agent.get_role() == "manager"


def test_manager_system_prompt(manager_agent):
    """Test Manager agent has appropriate system prompt."""
    prompt = manager_agent.get_system_prompt()
    assert "Technical Manager" in prompt
    assert "review" in prompt
    assert "approve" in prompt
    assert "Review Checklist" in prompt


def test_manager_context_limit(manager_agent):
    """Test Manager agent has correct context limit."""
    assert manager_agent.context_limit == 2000


@pytest.mark.asyncio
async def test_manager_reviews_prd(manager_agent, mock_llm_client):
    """Test Manager reviews PRD for feasibility."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD for Task API\n## Objectives\nBuild task management API",
    )

    response_dict = {
        "thought": "PRD is technically feasible",
        "action": "review",
        "content": "PRD approved, ready for architecture design",
        "target_agent": "engineer",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review the PRD", state, [])

    assert action.action == "review"
    assert action.target_agent == "engineer"
    assert "PRD" in action.content


@pytest.mark.asyncio
async def test_manager_approves_architecture(manager_agent, mock_llm_client):
    """Test Manager approves architecture for implementation."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD",
        architecture="# Architecture\nFastAPI with SQLAlchemy",
    )

    response_dict = {
        "thought": "Architecture is sound",
        "action": "approve",
        "content": "Architecture approved, proceed with implementation",
        "target_agent": "engineer",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Approve architecture", state, [])

    assert action.action == "approve"
    assert action.target_agent == "engineer"
    assert "Architecture" in action.content


@pytest.mark.asyncio
async def test_manager_requests_changes_on_prd(manager_agent, mock_llm_client):
    """Test Manager requests changes to PRD."""
    state = ProjectState(
        session_id="test",
        requirement="Build something",
        prd="# Incomplete PRD",
    )

    response_dict = {
        "thought": "PRD lacks technical details",
        "action": "review",
        "content": "PRD needs more technical specifications",
        "target_agent": "pm",
        "next_steps": ["Add API endpoints", "Specify data models"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review PRD", state, [])

    assert action.action == "review"
    assert action.target_agent == "pm"
    assert len(action.next_steps) > 0


@pytest.mark.asyncio
async def test_manager_approves_tests_for_completion(manager_agent, mock_llm_client):
    """Test Manager approves tests and marks project complete."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "code"},
        tests={"test_main.py": "tests"},
        active_phase="testing",
    )

    response_dict = {
        "thought": "All tests pass, project is complete",
        "action": "complete",
        "content": "Project completed successfully",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review tests", state, [])

    assert action.action == "complete"
    assert action.target_agent is None


@pytest.mark.asyncio
async def test_manager_includes_full_context(manager_agent, mock_llm_client):
    """Test Manager includes PRD, architecture, and code in context."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD content",
        architecture="# Architecture content",
        code_files={"main.py": "code content"},
    )

    response_dict = {
        "thought": "Reviewing full context",
        "action": "review",
        "content": "Review complete",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review project", state, [])

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<state>" in context
    assert "prd" in context
    assert "architecture" in context


@pytest.mark.asyncio
async def test_manager_with_conversation_history(manager_agent, mock_llm_client):
    """Test Manager uses conversation history for context."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD",
    )

    history = [
        AgentMessage(agent="pm", role="assistant", content="Here is the PRD"),
        AgentMessage(agent="engineer", role="assistant", content="I reviewed it"),
    ]

    response_dict = {
        "thought": "Context from history",
        "action": "review",
        "content": "Review based on history",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Continue review", state, history)

    mock_llm_client.structured_completion.assert_called_once()
    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<conversation>" in context


@pytest.mark.asyncio
async def test_manager_handles_code_review(manager_agent, mock_llm_client):
    """Test Manager reviews code quality."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "some code"},
    )

    response_dict = {
        "thought": "Code looks good, need tests",
        "action": "review",
        "content": "Code approved, proceed to testing",
        "target_agent": "tester",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review code", state, [])

    assert action.action == "review"
    assert action.target_agent == "tester"


@pytest.mark.asyncio
async def test_manager_requests_fixes_on_buggy_code(manager_agent, mock_llm_client):
    """Test Manager requests fixes for buggy code."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "buggy code"},
    )

    response_dict = {
        "thought": "Code has issues",
        "action": "review",
        "content": "Fix these bugs",
        "target_agent": "engineer",
        "next_steps": ["Fix import errors", "Handle exceptions properly"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Review code", state, [])

    assert action.action == "review"
    assert action.target_agent == "engineer"
    assert len(action.next_steps) > 0


@pytest.mark.asyncio
async def test_manager_uses_structured_completion(manager_agent, mock_llm_client):
    """Test Manager uses structured completion."""
    state = ProjectState(session_id="test", requirement="Build API")

    response_dict = {
        "thought": "Structured response",
        "action": "review",
        "content": "Review content",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await manager_agent.process("Test", state, [])

    mock_llm_client.structured_completion.assert_called_once()
    assert action.action == "review"
