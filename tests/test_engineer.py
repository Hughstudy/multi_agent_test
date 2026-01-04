"""Software Engineer agent tests."""

import pytest
from unittest.mock import AsyncMock, patch

from src.agents.engineer import SoftwareEngineerAgent
from src.core.state import ProjectState, AgentMessage, AgentAction


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        mock_client = AsyncMock()
        return mock_client


@pytest.fixture
def engineer_agent(mock_llm_client):
    """Create Software Engineer agent."""
    return SoftwareEngineerAgent(mock_llm_client)


def test_engineer_role(engineer_agent):
    """Test Engineer agent returns correct role."""
    assert engineer_agent.get_role() == "engineer"


def test_engineer_system_prompt(engineer_agent):
    """Test Engineer agent has appropriate system prompt."""
    prompt = engineer_agent.get_system_prompt()
    assert "Software Engineer" in prompt
    assert "design_architecture" in prompt
    assert "write_code" in prompt
    assert "Code Standards" in prompt
    assert "type hints" in prompt


def test_engineer_context_limit(engineer_agent):
    """Test Engineer agent has correct context limit."""
    assert engineer_agent.context_limit == 2000


@pytest.mark.asyncio
async def test_engineer_designs_architecture(engineer_agent, mock_llm_client):
    """Test Engineer designs architecture from PRD."""
    state = ProjectState(
        session_id="test",
        prd="# PRD\nBuild task management API with CRUD",
    )

    architecture = """# Architecture

## System Overview
FastAPI application for task management

## Components
- FastAPI app
- SQLAlchemy models
- CRUD endpoints

## File Structure
```
src/
├── main.py
├── models/
│   └── task.py
└── api/
    └── tasks.py
```
"""

    response_dict = {
        "thought": "Designing architecture based on PRD",
        "action": "design_architecture",
        "content": architecture,
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Design architecture", state, [])

    assert action.action == "design_architecture"
    assert "System Overview" in action.content
    assert "Components" in action.content


@pytest.mark.asyncio
async def test_engineer_writes_code(engineer_agent, mock_llm_client):
    """Test Engineer writes Python code from architecture."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch\nFastAPI with SQLAlchemy",
    )

    code = """from fastapi import FastAPI
from pydantic import BaseModel


app = FastAPI()


class Task(BaseModel):
    id: int
    title: str
    description: str


@app.get("/tasks")
async def get_tasks():
    return []
"""

    response_dict = {
        "thought": "Writing implementation code",
        "action": "write_code",
        "content": "Code written",
        "file_updates": {"main.py": code, "models/task.py": "from pydantic import BaseModel"},
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Write code", state, [])

    assert action.action == "write_code"
    assert "main.py" in action.file_updates
    assert "FastAPI" in action.file_updates["main.py"]


@pytest.mark.asyncio
async def test_engineer_uses_feature_based_organization(engineer_agent, mock_llm_client):
    """Test Engineer organizes code by features/modules."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
    )

    response_dict = {
        "thought": "Organizing by features",
        "action": "write_code",
        "content": "Code organized by features",
        "file_updates": {
            "tasks/models.py": "Task model",
            "tasks/api.py": "Task endpoints",
            "tasks/service.py": "Task logic",
        },
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Write code", state, [])

    assert action.action == "write_code"
    assert any("tasks/" in file for file in action.file_updates.keys())
    assert len(action.file_updates) >= 3


@pytest.mark.asyncio
async def test_engineer_includes_type_hints(engineer_agent, mock_llm_client):
    """Test Engineer code includes type hints."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
    )

    code_with_types = """from typing import List


def get_tasks() -> List[dict]:
    return []
"""

    response_dict = {
        "thought": "Writing with type hints",
        "action": "write_code",
        "content": "Code with types",
        "file_updates": {"main.py": code_with_types},
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Write code", state, [])

    assert "-> List[dict]" in action.file_updates["main.py"]


@pytest.mark.asyncio
async def test_engineer_includes_docstrings(engineer_agent, mock_llm_client):
    """Test Engineer code includes docstrings."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
    )

    code_with_docstrings = '''"""Task management functions."""


def create_task(title: str) -> dict:
    """Create a new task.

    Args:
        title: Task title

    Returns:
        Created task as dict
    """
    return {"id": 1, "title": title}
'''

    response_dict = {
        "thought": "Writing with docstrings",
        "action": "write_code",
        "content": "Code with docstrings",
        "file_updates": {"tasks.py": code_with_docstrings},
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Write code", state, [])

    assert '"""Task management functions."""' in action.file_updates["tasks.py"]
    assert "Args:" in action.file_updates["tasks.py"]
    assert "Returns:" in action.file_updates["tasks.py"]


@pytest.mark.asyncio
async def test_engineer_refactors_based_on_feedback(engineer_agent, mock_llm_client):
    """Test Engineer refactors code based on feedback."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "old code"},
    )

    response_dict = {
        "thought": "Refactoring based on feedback",
        "action": "write_code",
        "content": "Refactored code",
        "file_updates": {"main.py": "refactored code with improvements"},
        "next_steps": ["Run tests", "Verify functionality"],
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Refactor to add error handling", state, [])

    assert action.action == "write_code"
    assert "main.py" in action.file_updates
    assert len(action.next_steps) > 0


@pytest.mark.asyncio
async def test_engineer_includes_prd_in_context(engineer_agent, mock_llm_client):
    """Test Engineer includes PRD and architecture in context."""
    state = ProjectState(
        session_id="test",
        prd="# PRD content",
        architecture="# Architecture content",
    )

    response_dict = {
        "thought": "Using PRD and architecture",
        "action": "write_code",
        "content": "Code",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Write code", state, [])

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<state>" in context
    assert "prd" in context
    assert "architecture" in context


@pytest.mark.asyncio
async def test_engineer_with_conversation_history(engineer_agent, mock_llm_client):
    """Test Engineer uses conversation history."""
    state = ProjectState(
        session_id="test",
        prd="# PRD",
    )

    history = [
        AgentMessage(agent="manager", role="assistant", content="Design architecture"),
        AgentMessage(agent="engineer", role="assistant", content="Architecture designed"),
    ]

    response_dict = {
        "thought": "Based on history",
        "action": "write_code",
        "content": "Code",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Continue", state, history)

    call_args = mock_llm_client.structured_completion.call_args
    messages = call_args.kwargs["messages"]
    context = messages[0]["content"]

    assert "<conversation>" in context


@pytest.mark.asyncio
async def test_engineer_uses_structured_completion(engineer_agent, mock_llm_client):
    """Test Engineer uses structured completion."""
    state = ProjectState(session_id="test", prd="# PRD")

    response_dict = {
        "thought": "Structured response",
        "action": "design_architecture",
        "content": "Architecture",
    }

    mock_llm_client.structured_completion.return_value = response_dict

    action = await engineer_agent.process("Design", state, [])

    mock_llm_client.structured_completion.assert_called_once()
    assert action.action == "design_architecture"
