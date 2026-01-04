"""Flow manager tests."""

import pytest

from src.orchestrator.flow_manager import FlowManager
from src.core.state import AgentAction, ProjectState, AgentMessage


@pytest.fixture
def flow_manager():
    """Create flow manager instance."""
    return FlowManager()


def test_update_phase_to_architecture(flow_manager):
    """Test phase transition to architecture."""
    state = ProjectState(session_id="test", active_phase="requirements")
    action = AgentAction(
        thought="PRD complete",
        action="produce_prd",
        content="PRD done",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "architecture"


def test_update_phase_to_implementation(flow_manager):
    """Test phase transition to implementation."""
    state = ProjectState(session_id="test", active_phase="architecture")
    action = AgentAction(
        thought="Architecture ready",
        action="design_architecture",
        content="Architecture done",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "implementation"


def test_update_phase_to_testing(flow_manager):
    """Test phase transition to testing."""
    state = ProjectState(session_id="test", active_phase="implementation")
    action = AgentAction(
        thought="Code written",
        action="write_code",
        content="Code is ready",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "testing"


def test_update_phase_to_complete(flow_manager):
    """Test phase transition to complete."""
    state = ProjectState(session_id="test", active_phase="testing")
    action = AgentAction(
        thought="Tests written",
        action="write_tests",
        content="Tests are ready",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "complete"


def test_update_phase_to_waiting_user(flow_manager):
    """Test phase transition to waiting user."""
    state = ProjectState(session_id="test", active_phase="requirements")
    action = AgentAction(
        thought="Need information",
        action="clarify",
        content="Need info",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "waiting_user"


def test_should_compress_true(flow_manager):
    """Test should_compress returns True for long conversations."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(10)
    ]

    assert flow_manager.should_compress_context(conversation) is True


def test_should_compress_false(flow_manager):
    """Test should_compress returns False for short conversations."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(3)
    ]

    assert flow_manager.should_compress_context(conversation) is False


def test_compress_context_no_change(flow_manager):
    """Test compressing short conversation doesn't change it."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(3)
    ]

    compressed = flow_manager.compress_context(conversation, limit=5)
    assert len(compressed) == 3


def test_compress_context_truncates(flow_manager):
    """Test compressing truncates long conversations."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(10)
    ]

    compressed = flow_manager.compress_context(conversation, limit=5)
    assert len(compressed) == 5
    assert all(msg.agent == "test" for msg in compressed)


def test_compress_custom_limit(flow_manager):
    """Test compressing with custom limit."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(10)
    ]

    compressed = flow_manager.compress_context(conversation, limit=7)
    assert len(compressed) == 7
