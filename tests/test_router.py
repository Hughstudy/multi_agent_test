"""Router tests."""

import pytest

from src.orchestrator.router import Router
from src.core.state import AgentAction, ProjectState


@pytest.fixture
def router():
    """Create router instance."""
    return Router()


def test_pm_to_manager_after_prd(router):
    """Test routing from PM to Manager after PRD production."""
    action = AgentAction(
        thought="PRD complete",
        action="produce_prd",
        content="PRD content",
    )
    state = ProjectState(session_id="test", prd="PRD content")

    next_agent = router.determine_next_agent("pm", action, state)
    assert next_agent == "manager"


@pytest.mark.xfail(reason="Investigate pytest/pydantic compatibility issue")
def test_pm_to_user_on_clarify(router):
    """Test routing from PM to user when clarification needed."""
    action = AgentAction(
        thought="Need more info",
        action="clarify",
        questions=["What features?"],
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("pm", action, state)
    assert next_agent == "user"


def test_manager_to_engineer_after_prd_review(router):
    """Test routing from Manager to Engineer after PRD review."""
    action = AgentAction(
        thought="PRD approved",
        action="review",
        content="Start implementation",
        target_agent="engineer",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD content",
        architecture=None,
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "engineer"


def test_manager_to_tester_after_code_review(router):
    """Test routing from Manager to Tester after code review."""
    action = AgentAction(
        thought="Code ready for testing",
        action="review",
        content="Write tests",
        target_agent="tester",
    )
    state = ProjectState(
        session_id="test",
        code_files={"main.py": "code"},
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "tester"


def test_engineer_to_manager_after_code(router):
    """Test routing from Engineer to Manager after writing code."""
    action = AgentAction(
        thought="Code written",
        action="write_code",
        content="Code is ready",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("engineer", action, state)
    assert next_agent == "manager"


def test_tester_to_manager_after_tests(router):
    """Test routing from Tester to Manager after writing tests."""
    action = AgentAction(
        thought="Tests written",
        action="write_tests",
        content="Tests are ready",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("tester", action, state)
    assert next_agent == "manager"


def test_tester_to_engineer_on_fixes_requested(router):
    """Test routing from Tester to Engineer when fixes needed."""
    action = AgentAction(
        thought="Issues found",
        action="request_fixes",
        content="Fix these bugs",
        target_agent="engineer",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("tester", action, state)
    assert next_agent == "engineer"


def test_manager_complete_on_approve(router):
    """Test routing from Manager to complete on final approval."""
    action = AgentAction(
        thought="Everything complete",
        action="complete",
        content="Project done",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
        active_phase="complete",
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent is None


def test_user_to_pm(router):
    """Test routing from user to PM."""
    action = AgentAction(
        thought="User input",
        action="handoff",
        content="My requirement",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("user", action, state)
    assert next_agent == "pm"


def test_should_continue_incomplete(router):
    """Test should_continue returns True for incomplete state."""
    state = ProjectState(session_id="test", prd="PRD")
    assert router.should_continue(state) is True


def test_should_continue_complete(router):
    """Test should_continue returns False for complete state."""
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
        active_phase="complete",
    )

    assert router.should_continue(state) is False


def test_should_continue_waiting_user(router):
    """Test should_continue returns True when waiting for user."""
    state = ProjectState(session_id="test", needs_clarification=True)
    assert router.should_continue(state) is True
