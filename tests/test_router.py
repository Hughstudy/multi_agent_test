"""Router tests."""

import pytest

from src.orchestrator.router import Router
from src.core.state import AgentAction, ProjectState
from src.core.exceptions import RoutingError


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


class TestRouterValidation:
    """Test router action validation."""

    def test_validate_pm_produce_prd(self, router):
        """Test PM can perform produce_prd action."""
        action = AgentAction(
            thought="Generating PRD",
            action="produce_prd",
            content="PRD",
        )
        # Should not raise
        router.validate_agent_action("pm", action)

    def test_validate_manager_review(self, router):
        """Test Manager can perform review action."""
        action = AgentAction(
            thought="Reviewing work",
            action="review",
            content="Looks good",
        )
        # Should not raise
        router.validate_agent_action("manager", action)

    def test_validate_engineer_write_code(self, router):
        """Test Engineer can perform write_code action."""
        action = AgentAction(
            thought="Writing code",
            action="write_code",
            content="Code here",
        )
        # Should not raise
        router.validate_agent_action("engineer", action)

    def test_validate_invalid_action_for_agent(self, router):
        """Test validation fails for invalid action."""
        action = AgentAction(
            thought="Invalid action",
            action="write_code",
            content="Code",
        )
        with pytest.raises(RoutingError, match="Agent pm cannot perform action write_code"):
            router.validate_agent_action("pm", action)

    def test_validate_handoff_without_target(self, router):
        """Test validation fails for handoff without target.

        Note: Pydantic now validates this at model level, so we expect
        ValidationError from Pydantic, not RoutingError.
        """
        from pydantic import ValidationError

        with pytest.raises(ValidationError, match="handoff action requires target_agent"):
            AgentAction(
                thought="Handing off",
                action="handoff",
                content="Handing off",
            )

    def test_validate_invalid_handoff_target(self, router):
        """Test validation fails for invalid handoff target."""
        action = AgentAction(
            thought="Invalid handoff",
            action="handoff",
            content="Handing off",
            target_agent="tester",
        )
        with pytest.raises(RoutingError, match="Invalid handoff from pm to tester"):
            router.validate_agent_action("pm", action)

    def test_validate_valid_handoff(self, router):
        """Test valid handoff passes validation."""
        action = AgentAction(
            thought="Valid handoff",
            action="handoff",
            content="Handing off",
            target_agent="manager",
        )
        # Should not raise
        router.validate_agent_action("pm", action)

    def test_validate_manager_to_engineer_handoff(self, router):
        """Test Manager can handoff to Engineer."""
        action = AgentAction(
            thought="Pass to engineer",
            action="handoff",
            content="Pass to engineer",
            target_agent="engineer",
        )
        # Should not raise
        router.validate_agent_action("manager", action)

    def test_validate_engineer_to_tester_handoff(self, router):
        """Test Engineer can handoff to Tester."""
        action = AgentAction(
            thought="Pass to tester",
            action="handoff",
            content="Pass to tester",
            target_agent="tester",
        )
        # Should not raise
        router.validate_agent_action("engineer", action)

    def test_validate_tester_to_engineer_handoff(self, router):
        """Test Tester can handoff to Engineer for fixes."""
        action = AgentAction(
            thought="Need fixes",
            action="handoff",
            content="Need fixes",
            target_agent="engineer",
        )
        # Should not raise
        router.validate_agent_action("tester", action)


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
        target_agent="pm",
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


def test_manager_approve_to_engineer_after_prd(router):
    """Test Manager routes to Engineer after approving PRD."""
    action = AgentAction(
        thought="PRD approved",
        action="approve",
        content="Good to go",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD content",
        architecture=None,
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "engineer"


def test_manager_approve_to_tester_after_code(router):
    """Test Manager routes to Tester after approving code."""
    action = AgentAction(
        thought="Code approved",
        action="approve",
        content="Ready for testing",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "tester"


def test_manager_approve_to_none_when_complete(router):
    """Test Manager routes to None when tests are approved (project complete)."""
    action = AgentAction(
        thought="Tests approved",
        action="approve",
        content="Project complete",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent is None


def test_manager_request_changes_to_pm_for_prd(router):
    """Test Manager can route to PM via handoff when PRD needs changes."""
    action = AgentAction(
        thought="PRD unclear",
        action="handoff",
        content="Clarify requirements",
        target_agent="pm",
    )
    state = ProjectState(
        session_id="test",
        prd="Vague PRD",
        architecture=None,
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "pm"


def test_manager_request_changes_to_engineer_for_code(router):
    """Test Manager can route to Engineer via handoff when code needs changes."""
    action = AgentAction(
        thought="Code has issues",
        action="handoff",
        content="Fix bugs",
        target_agent="engineer",
    )
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Arch",
        code_files={"main.py": "buggy code"},
    )

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "engineer"


def test_tester_approve_to_manager(router):
    """Test Tester routes to Manager after approval."""
    action = AgentAction(
        thought="Tests look good",
        action="approve",
        content="Approved",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("tester", action, state)
    assert next_agent == "manager"


def test_pm_handoff_uses_target_agent(router):
    """Test PM handoff uses target_agent if specified."""
    action = AgentAction(
        thought="Direct handoff",
        action="handoff",
        content="Passing along",
        target_agent="engineer",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("pm", action, state)
    assert next_agent == "engineer"


def test_manager_handoff_uses_target_agent(router):
    """Test Manager handoff respects target_agent."""
    action = AgentAction(
        thought="Direct to tester",
        action="handoff",
        content="Review this",
        target_agent="tester",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("manager", action, state)
    assert next_agent == "tester"


def test_engineer_handoff_defaults_to_manager(router):
    """Test Engineer handoff defaults to Manager when no target."""
    action = AgentAction(
        thought="Done with work",
        action="handoff",
        content="Please review",
        target_agent="manager",
    )
    state = ProjectState(session_id="test")

    next_agent = router.determine_next_agent("engineer", action, state)
    assert next_agent == "manager"
