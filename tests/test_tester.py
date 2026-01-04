"""QA Tester agent tests."""

import pytest
from unittest.mock import AsyncMock, patch

from src.agents.tester import QATesterAgent
from src.core.state import ProjectState, AgentMessage, AgentAction


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        mock_client = AsyncMock()
        return mock_client


@pytest.fixture
def tester_agent(mock_llm_client):
    """Create QA Tester agent."""
    return QATesterAgent(mock_llm_client)


def test_tester_role(tester_agent):
    """Test Tester agent returns correct role."""
    assert tester_agent.get_role() == "tester"


def test_tester_system_prompt(tester_agent):
    """Test Tester agent has appropriate system prompt."""
    prompt = tester_agent.get_system_prompt()
    assert "QA Tester" in prompt
    assert "review_code" in prompt
    assert "write_tests" in prompt
    assert "pytest" in prompt
    assert "Test Standards" in prompt


def test_tester_context_limit(tester_agent):
    """Test Tester agent has correct context limit."""
    assert tester_agent.context_limit == 2000


@pytest.mark.asyncio
async def test_tester_reviews_code_quality(tester_agent, mock_llm_client):
    """Test Tester reviews code for quality."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "from fastapi import FastAPI"},
    )

    response_dict = {
        "thought": "Reviewing code quality",
        "action": "review_code",
        "content": "Code looks good, has proper imports and structure",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review code", state, [])

    assert action.action == "review_code"
    assert "code" in action.content.lower()


@pytest.mark.asyncio
async def test_tester_writes_pytest_tests(tester_agent, mock_llm_client):
    """Test Tester writes pytest tests."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
        code_files={"tasks/api.py": "def get_tasks(): return []"},
    )

    test_code = """import pytest
from tasks.api import get_tasks


def test_get_tasks():
    \"\"\"Test getting tasks.\"\"\"
    result = get_tasks()
    assert isinstance(result, list)
"""

    response_dict = {
        "thought": "Writing pytest tests",
        "action": "write_tests",
        "content": "Tests generated",
        "file_updates": {"test_tasks.py": test_code},
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Write tests", state, [])

    assert action.action == "write_tests"
    assert "test_tasks.py" in action.file_updates
    assert "import pytest" in action.file_updates["test_tasks.py"]
    assert "def test_" in action.file_updates["test_tasks.py"]


@pytest.mark.asyncio
async def test_tester_includes_test_fixtures(tester_agent, mock_llm_client):
    """Test Tester uses pytest fixtures."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        code_files={"tasks/models.py": "class Task: pass"},
    )

    conftest = """import pytest


@pytest.fixture
def sample_task():
    return Task(id=1, title="Test Task")
"""

    response_dict = {
        "thought": "Adding fixtures",
        "action": "write_tests",
        "content": "Tests with fixtures",
        "file_updates": {
            "conftest.py": conftest,
            "test_tasks.py": "def test_task(sample_task): pass",
        },
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Write tests", state, [])

    assert action.action == "write_tests"
    assert "conftest.py" in action.file_updates
    assert "@pytest.fixture" in action.file_updates["conftest.py"]


@pytest.mark.asyncio
async def test_tester_covers_happy_and_edge_cases(tester_agent, mock_llm_client):
    """Test Tester covers happy paths and edge cases."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        code_files={"tasks/api.py": "def create_task(title): return {}"},
    )

    tests = """import pytest


def test_create_task_success():
    \"\"\"Test successful task creation.\"\"\"
    result = create_task("Test Task")
    assert result is not None


def test_create_task_empty_title():
    \"\"\"Test task creation with empty title.\"\"\"
    with pytest.raises(ValueError):
        create_task("")


def test_create_task_long_title():
    \"\"\"Test task creation with very long title.\"\"\"
    result = create_task("a" * 1000)
    assert result is not None
"""

    response_dict = {
        "thought": "Covering edge cases",
        "action": "write_tests",
        "content": "Comprehensive tests",
        "file_updates": {"test_tasks.py": tests},
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Write tests", state, [])

    assert action.action == "write_tests"
    assert "success" in action.file_updates["test_tasks.py"]
    assert "empty" in action.file_updates["test_tasks.py"].lower()
    assert "long" in action.file_updates["test_tasks.py"].lower()


@pytest.mark.asyncio
async def test_tester_reports_bugs(tester_agent, mock_llm_client):
    """Test Tester identifies and reports bugs."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        code_files={"main.py": "def divide(a, b): return a / b"},
    )

    response_dict = {
        "thought": "Found division by zero bug",
        "action": "report_issues",
        "content": "Found bugs in code",
        "next_steps": ["Add error handling for division by zero", "Add input validation"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review code", state, [])

    assert action.action == "report_issues"
    assert len(action.next_steps) > 0


@pytest.mark.asyncio
async def test_tester_requests_fixes(tester_agent, mock_llm_client):
    """Test Tester requests fixes from engineer."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        code_files={"tasks/api.py": "buggy code"},
    )

    response_dict = {
        "thought": "Code has issues",
        "action": "request_fixes",
        "content": "Need to fix import errors and add error handling",
        "target_agent": "engineer",
        "next_steps": ["Fix import statement", "Add try-except blocks"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review code", state, [])

    assert action.action == "request_fixes"
    assert action.target_agent == "engineer"
    assert len(action.next_steps) > 0


@pytest.mark.asyncio
async def test_tester_approves_for_completion(tester_agent, mock_llm_client):
    """Test Tester approves code and tests for completion."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "good code"},
        tests={"test_main.py": "good tests"},
    )

    response_dict = {
        "thought": "All tests pass, code is ready",
        "action": "approve",
        "content": "Code and tests approved for completion",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review for completion", state, [])

    assert action.action == "approve"
    assert "approved" in action.content.lower()


@pytest.mark.asyncio
async def test_tester_includes_code_in_context(tester_agent, mock_llm_client):
    """Test Tester includes code and architecture in context."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "code"},
    )

    response_dict = {
        "thought": "Using code context",
        "action": "review_code",
        "content": "Review",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review", state, [])

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<state>" in context
    assert "code_files" in context
    assert "architecture" in context


@pytest.mark.asyncio
async def test_tester_with_conversation_history(tester_agent, mock_llm_client):
    """Test Tester uses conversation history."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        code_files={"main.py": "code"},
    )

    history = [
        AgentMessage(agent="manager", role="assistant", content="Review this code"),
        AgentMessage(agent="engineer", role="assistant", content="I fixed the issues"),
    ]

    response_dict = {
        "thought": "Based on history",
        "action": "write_tests",
        "content": "Tests",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Continue", state, history)

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<conversation>" in context


@pytest.mark.asyncio
async def test_tester_uses_structured_completion(tester_agent, mock_llm_client):
    """Test Tester uses structured completion."""
    state = ProjectState(session_id="test", code_files={"main.py": "code"})

    response_dict = {
        "thought": "Structured response",
        "action": "review_code",
        "content": "Review",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await tester_agent.process("Review", state, [])

    mock_llm_client.structured_completion.assert_called_once()
    assert action.action == "review_code"
