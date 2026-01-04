"""State manager tests."""

import pytest
from src.core.state import StateManager, ProjectState, AgentMessage


@pytest.fixture
def state_manager():
    """Create state manager instance."""
    return StateManager()


def test_create_state(state_manager):
    """Test creating a new state."""
    state = state_manager.create_state("session-1", "Build an API")

    assert state.session_id == "session-1"
    assert state.requirement == "Build an API"
    assert state.active_phase == "requirements"
    assert len(state.conversation) == 0
    assert "session-1" in state_manager.states


def test_get_state(state_manager):
    """Test getting an existing state."""
    state_manager.create_state("session-2", "Test requirement")
    retrieved = state_manager.get_state("session-2")

    assert retrieved is not None
    assert retrieved.session_id == "session-2"
    assert retrieved.requirement == "Test requirement"


def test_get_nonexistent_state(state_manager):
    """Test getting a non-existent state."""
    retrieved = state_manager.get_state("nonexistent")
    assert retrieved is None


def test_update_state(state_manager):
    """Test updating state fields."""
    state_manager.create_state("session-3", "Original")
    updated = state_manager.update_state("session-3", {"prd": "PRD content"})

    assert updated.prd == "PRD content"
    assert updated.requirement == "Original"  # Unchanged
    assert updated.last_updated is not None


def test_update_nonexistent_state(state_manager):
    """Test updating non-existent state raises error."""
    with pytest.raises(KeyError):
        state_manager.update_state("nonexistent", {"prd": "test"})


def test_add_message(state_manager):
    """Test adding message to conversation."""
    state_manager.create_state("session-4", "Test")
    message = AgentMessage(agent="pm", role="assistant", content="Hello")

    state_manager.add_message("session-4", message)

    state = state_manager.get_state("session-4")
    assert len(state.conversation) == 1
    assert state.conversation[0].content == "Hello"


def test_add_message_nonexistent_state(state_manager):
    """Test adding message to non-existent state raises error."""
    message = AgentMessage(agent="pm", role="assistant", content="Test")
    with pytest.raises(KeyError):
        state_manager.add_message("nonexistent", message)


def test_delete_state(state_manager):
    """Test deleting a state."""
    state_manager.create_state("session-5", "Test")
    assert "session-5" in state_manager.states

    state_manager.delete_state("session-5")
    assert "session-5" not in state_manager.states


def test_delete_nonexistent_state(state_manager):
    """Test deleting non-existent state (should not raise)."""
    state_manager.delete_state("nonexistent")  # Should not raise


def test_list_sessions(state_manager):
    """Test listing all active sessions."""
    state_manager.create_state("session-1", "Test 1")
    state_manager.create_state("session-2", "Test 2")
    state_manager.create_state("session-3", "Test 3")

    sessions = state_manager.list_sessions()
    assert len(sessions) == 3
    assert "session-1" in sessions
    assert "session-2" in sessions
    assert "session-3" in sessions


def test_update_multiple_fields(state_manager):
    """Test updating multiple fields at once."""
    state_manager.create_state("session-6", "Original")
    updated = state_manager.update_state(
        "session-6",
        {"prd": "PRD", "architecture": "Architecture", "active_phase": "implementation"},
    )

    assert updated.prd == "PRD"
    assert updated.architecture == "Architecture"
    assert updated.active_phase == "implementation"
    assert updated.requirement == "Original"


def test_conversation_order(state_manager):
    """Test that messages are added in order."""
    state_manager.create_state("session-7", "Test")

    for i in range(3):
        message = AgentMessage(agent="pm", role="assistant", content=f"Message {i}")
        state_manager.add_message("session-7", message)

    state = state_manager.get_state("session-7")
    assert len(state.conversation) == 3
    assert state.conversation[0].content == "Message 0"
    assert state.conversation[1].content == "Message 1"
    assert state.conversation[2].content == "Message 2"
