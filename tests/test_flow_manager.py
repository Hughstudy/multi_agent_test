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


def test_update_phase_with_approve(flow_manager):
    """Test phase transition with approve action."""
    state = ProjectState(
        session_id="test",
        active_phase="requirements",
        prd="PRD content",
    )
    action = AgentAction(
        thought="PRD approved",
        action="approve",
        content="Ready for architecture",
        target_agent="engineer",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "architecture"


def test_update_phase_stays_on_review(flow_manager):
    """Test phase doesn't change on review action."""
    state = ProjectState(session_id="test", active_phase="architecture")
    action = AgentAction(
        thought="Reviewing",
        action="review",
        content="Checking architecture",
    )

    new_phase = flow_manager.update_phase(state, action)
    assert new_phase == "architecture"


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


def test_should_compress_custom_threshold(flow_manager):
    """Test should_compress with custom threshold."""
    conversation = [
        AgentMessage(agent="test", role="assistant", content=f"Msg {i}") for i in range(3)
    ]

    assert flow_manager.should_compress_context(conversation, threshold=2) is True
    assert flow_manager.should_compress_context(conversation, threshold=5) is False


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


def test_get_phase_progress(flow_manager):
    """Test phase progress calculation."""
    # Requirements phase = 0% progress
    state = ProjectState(session_id="test", active_phase="requirements")
    assert flow_manager.get_phase_progress(state) == 0.0

    # Architecture phase = 25% progress
    state = ProjectState(session_id="test", active_phase="architecture")
    assert flow_manager.get_phase_progress(state) == 0.25

    # Implementation phase = 50% progress
    state = ProjectState(session_id="test", active_phase="implementation")
    assert flow_manager.get_phase_progress(state) == 0.5

    # Testing phase = 75% progress
    state = ProjectState(session_id="test", active_phase="testing")
    assert flow_manager.get_phase_progress(state) == 0.75

    # Complete phase = 100% progress
    state = ProjectState(session_id="test", active_phase="complete")
    assert flow_manager.get_phase_progress(state) == 1.0

    # Waiting phase = 0% progress (not in main flow)
    state = ProjectState(session_id="test", active_phase="waiting_user")
    assert flow_manager.get_phase_progress(state) == 0.0


def test_get_next_expected_phase(flow_manager):
    """Test getting next expected phase."""
    # With PRD only, expect architecture
    state = ProjectState(session_id="test", active_phase="requirements", prd="PRD")
    assert flow_manager.get_next_expected_phase(state) == "architecture"

    # With architecture, expect implementation
    state = ProjectState(
        session_id="test",
        active_phase="architecture",
        prd="PRD",
        architecture="Architecture",
    )
    assert flow_manager.get_next_expected_phase(state) == "implementation"

    # Complete phase returns None
    state = ProjectState(
        session_id="test",
        active_phase="complete",
        prd="PRD",
        architecture="Architecture",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
    )
    assert flow_manager.get_next_expected_phase(state) is None


def test_infer_next_phase_from_state(flow_manager):
    """Test inferring next phase from artifacts."""
    # Empty state -> requirements
    state = ProjectState(session_id="test")
    assert flow_manager._infer_next_phase_from_state(state) == "requirements"

    # With PRD -> architecture
    state = ProjectState(session_id="test", prd="PRD")
    assert flow_manager._infer_next_phase_from_state(state) == "architecture"

    # With architecture -> implementation
    state = ProjectState(session_id="test", prd="PRD", architecture="Arch")
    assert flow_manager._infer_next_phase_from_state(state) == "implementation"

    # With code -> testing
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
    )
    assert flow_manager._infer_next_phase_from_state(state) == "testing"

    # With tests -> complete
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
    )
    assert flow_manager._infer_next_phase_from_state(state) == "complete"
