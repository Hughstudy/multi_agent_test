"""Tests for data models."""

import pytest
from datetime import datetime
from src.core.state import (
    AgentMessage,
    AgentAction,
    ProjectState,
    SessionRequest,
    WebSocketMessage,
    AgentContext,
)


def test_agent_message_creation():
    """Test creating an agent message."""
    msg = AgentMessage(
        agent="pm",
        role="assistant",
        content="This is a message",
    )
    assert msg.agent == "pm"
    assert msg.role == "assistant"
    assert msg.content == "This is a message"
    assert isinstance(msg.timestamp, datetime)
    assert msg.metadata == {}


def test_agent_message_with_metadata():
    """Test agent message with metadata."""
    msg = AgentMessage(
        agent="user",
        role="user",
        content="User input",
        metadata={"key": "value"},
    )
    assert msg.metadata == {"key": "value"}


def test_agent_action_valid_types():
    """Test valid agent action types."""
    action = AgentAction(
        thought="Reasoning",
        action="produce_prd",
        content="PRD content",
        target_agent="manager",
    )
    assert action.action == "produce_prd"
    assert action.target_agent == "manager"


def test_agent_action_all_fields():
    """Test agent action with all fields."""
    action = AgentAction(
        thought="Test reasoning",
        action="write_code",
        content="Code content",
        target_agent="tester",
        file_updates={"src/main.py": "code"},
        next_steps=["Test code"],
        questions=["Is this correct?"],
    )
    assert len(action.file_updates) == 1
    assert len(action.next_steps) == 1
    assert len(action.questions) == 1


def test_project_state_creation():
    """Test creating project state."""
    state = ProjectState(session_id="test-session", requirement="Build an API")
    assert state.session_id == "test-session"
    assert state.requirement == "Build an API"
    assert state.active_phase == "requirements"
    assert state.needs_clarification is False
    assert len(state.conversation) == 0


def test_project_state_updates():
    """Test updating project state."""
    state = ProjectState(session_id="test", requirement="Test")
    state.prd = "PRD content"
    state.architecture = "Architecture"
    state.code_files = {"main.py": "code"}
    state.active_phase = "implementation"

    assert state.prd == "PRD content"
    assert state.architecture == "Architecture"
    assert state.code_files == {"main.py": "code"}
    assert state.active_phase == "implementation"


def test_session_request_validation():
    """Test session request validation."""
    req = SessionRequest(requirement="Build a REST API")
    assert req.requirement == "Build a REST API"


def test_session_request_empty_requirement():
    """Test that empty requirement raises error."""
    with pytest.raises(Exception):
        SessionRequest(requirement="")


def test_websocket_message_types():
    """Test WebSocket message types."""
    msg1 = WebSocketMessage(type="message", data={"content": "test"})
    msg2 = WebSocketMessage(type="agent_action", data={"action": "produce_prd"})
    msg3 = WebSocketMessage(type="state_update", data={"phase": "architecture"})

    assert msg1.type == "message"
    assert msg2.type == "agent_action"
    assert msg3.type == "state_update"


def test_agent_context_creation():
    """Test creating agent context."""
    ctx = AgentContext(
        role="pm",
        system_prompt="You are PM",
        relevant_state={"prd": "content"},
        recent_messages=[],
        current_task="Generate PRD",
    )
    assert ctx.role == "pm"
    assert ctx.system_prompt == "You are PM"
    assert ctx.context_limit == 2000


def test_agent_context_custom_limit():
    """Test agent context with custom limit."""
    ctx = AgentContext(
        role="engineer",
        system_prompt="You are Engineer",
        relevant_state={},
        recent_messages=[],
        current_task="Write code",
        context_limit=1500,
    )
    assert ctx.context_limit == 1500


def test_project_state_serialization():
    """Test project state serialization."""
    state = ProjectState(session_id="test", requirement="Test")
    state_dict = state.model_dump()
    assert "session_id" in state_dict
    assert "requirement" in state_dict
    assert "conversation" in state_dict
