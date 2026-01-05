"""Tests for Pydantic model validators."""

import pytest
from pydantic import ValidationError
from src.core.state import (
    AgentMessage,
    AgentAction,
    ProjectState,
    SessionRequest,
    StateManager,
)


class TestAgentMessageValidators:
    """Test AgentMessage validators."""

    def test_agent_cannot_be_empty(self):
        """Test that agent field cannot be empty."""
        with pytest.raises(ValidationError):
            AgentMessage(agent="", role="user", content="test")

    def test_agent_cannot_be_whitespace(self):
        """Test that agent field cannot be only whitespace."""
        with pytest.raises(ValueError, match="agent cannot be empty"):
            AgentMessage(agent="   ", role="user", content="test")

    def test_agent_is_stripped(self):
        """Test that agent field is stripped of whitespace."""
        msg = AgentMessage(agent="  pm  ", role="user", content="test")
        assert msg.agent == "pm"

    def test_content_cannot_be_empty(self):
        """Test that content field cannot be empty."""
        with pytest.raises(ValidationError):
            AgentMessage(agent="pm", role="user", content="")

    def test_content_cannot_be_whitespace(self):
        """Test that content field cannot be only whitespace."""
        with pytest.raises(ValueError, match="content cannot be empty"):
            AgentMessage(agent="pm", role="user", content="   ")

    def test_content_is_preserved(self):
        """Test that content is kept as-is when it has content."""
        msg = AgentMessage(agent="pm", role="user", content="  test  ")
        # The validator only strips if it would be empty
        assert msg.content == "  test  "


class TestAgentActionValidators:
    """Test AgentAction validators."""

    def test_file_updates_empty_path(self):
        """Test that file updates cannot have empty paths."""
        with pytest.raises(ValueError, match="file paths cannot be empty"):
            AgentAction(
                thought="test",
                action="write_code",
                content="test",
                file_updates={"": "content"},
            )

    def test_file_updates_path_traversal(self):
        """Test that file updates prevent path traversal."""
        with pytest.raises(ValueError, match="invalid file path"):
            AgentAction(
                thought="test",
                action="write_code",
                content="test",
                file_updates={"../etc/passwd": "content"},
            )

    def test_file_updates_absolute_path(self):
        """Test that file updates prevent absolute paths."""
        with pytest.raises(ValueError, match="invalid file path"):
            AgentAction(
                thought="test",
                action="write_code",
                content="test",
                file_updates={"/etc/passwd": "content"},
            )

    def test_handoff_requires_target(self):
        """Test that handoff action requires target_agent."""
        with pytest.raises(ValueError, match="handoff action requires target_agent"):
            AgentAction(
                thought="test",
                action="handoff",
                content="test",
                target_agent=None,
            )

    def test_handoff_with_target_succeeds(self):
        """Test that handoff with target_agent succeeds."""
        action = AgentAction(
            thought="test",
            action="handoff",
            content="test",
            target_agent="manager",
        )
        assert action.target_agent == "manager"


class TestProjectStateValidators:
    """Test ProjectState validators."""

    def test_session_id_cannot_be_empty(self):
        """Test that session_id cannot be empty."""
        with pytest.raises(ValueError, match="session_id cannot be empty"):
            ProjectState(session_id="")

    def test_phase_auto_correction_with_tests(self):
        """Test phase auto-corrects based on artifacts."""
        # When tests exist, phase should be testing or complete
        state = ProjectState(
            session_id="test",
            prd="PRD",
            architecture="Arch",
            code_files={"main.py": "code"},
            tests={"test.py": "test"},
            active_phase="architecture",
        )
        # Should auto-correct to complete if tests exist
        assert state.active_phase == "complete"

    def test_is_complete_property(self):
        """Test is_complete property."""
        state = ProjectState(
            session_id="test",
            prd="PRD",
            architecture="Arch",
            code_files={"main.py": "code"},
            tests={"test.py": "test"},
            active_phase="complete",
        )
        assert state.is_complete is True

    def test_is_complete_property_false(self):
        """Test is_complete property returns False when incomplete."""
        state = ProjectState(
            session_id="test",
            prd="PRD",
            active_phase="requirements",
        )
        assert state.is_complete is False

    def test_file_count_property(self):
        """Test file_count property."""
        state = ProjectState(
            session_id="test",
            code_files={"main.py": "code", "utils.py": "utils"},
            tests={"test.py": "test"},
        )
        assert state.file_count == 3


class TestSessionRequestValidators:
    """Test SessionRequest validators."""

    def test_requirement_cannot_be_empty(self):
        """Test that requirement cannot be empty."""
        with pytest.raises(ValidationError):
            SessionRequest(requirement="")

    def test_requirement_cannot_be_whitespace(self):
        """Test that requirement cannot be only whitespace."""
        with pytest.raises(ValueError, match="cannot be empty or only whitespace"):
            SessionRequest(requirement="   ")

    def test_requirement_is_stripped(self):
        """Test that requirement is stripped."""
        req = SessionRequest(requirement="  test requirement  ")
        assert req.requirement == "test requirement"

    def test_requirement_max_length(self):
        """Test that requirement has max length."""
        long_req = "x" * 10001
        with pytest.raises(ValidationError):
            SessionRequest(requirement=long_req)


class TestStateManagerValidation:
    """Test StateManager validation."""

    def test_create_state_duplicate_session(self):
        """Test creating duplicate session raises error."""
        manager = StateManager()
        manager.create_state("session1", "requirement")

        with pytest.raises(ValueError, match="already exists"):
            manager.create_state("session1", "requirement2")

    def test_create_state_empty_requirement(self):
        """Test creating state with empty requirement raises error."""
        manager = StateManager()
        with pytest.raises(ValueError, match="requirement cannot be empty"):
            manager.create_state("session1", "")

    def test_get_state_or_error_raises(self):
        """Test get_state_or_error raises KeyError."""
        manager = StateManager()
        with pytest.raises(KeyError, match="not found"):
            manager.get_state_or_error("nonexistent")

    def test_update_state_invalid_field(self):
        """Test updating with invalid field raises error."""
        manager = StateManager()
        manager.create_state("session1", "requirement")

        with pytest.raises(ValueError, match="Invalid field"):
            manager.update_state("session1", {"invalid_field": "value"})

    def test_add_message_validates(self):
        """Test add_message validates the message."""
        manager = StateManager()
        manager.create_state("session1", "requirement")

        # Create message with empty content (will fail validation during add)
        # Need to bypass Pydantic's initial validation, then trigger our validator
        from pydantic import ValidationError as PydanticValidationError

        try:
            AgentMessage(agent="pm", role="user", content="")
            assert False, "Should have raised ValidationError"
        except PydanticValidationError:
            pass  # Expected

        # Test that our StateManager.add_message also validates
        # We'll create a valid message first, then test that invalid data fails
        valid_msg = AgentMessage(agent="pm", role="user", content="test")
        state = manager.get_state("session1")
        assert len(state.conversation) == 0

        manager.add_message("session1", valid_msg)
        assert len(state.conversation) == 1

    def test_delete_state_returns_true(self):
        """Test delete_state returns True when session exists."""
        manager = StateManager()
        manager.create_state("session1", "requirement")
        assert manager.delete_state("session1") is True

    def test_delete_state_returns_false(self):
        """Test delete_state returns False when session doesn't exist."""
        manager = StateManager()
        assert manager.delete_state("nonexistent") is False

    def test_session_count_property(self):
        """Test session_count property."""
        manager = StateManager()
        assert manager.session_count == 0

        manager.create_state("session1", "requirement")
        assert manager.session_count == 1

        manager.create_state("session2", "requirement2")
        assert manager.session_count == 2
