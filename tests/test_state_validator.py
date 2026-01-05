"""Tests for state transition validator."""


from src.core.state import (
    ProjectState,
    AgentMessage,
    StateTransitionValidator,
)


class TestStateTransitionValidator:
    """Test state transition validation."""

    def test_valid_phase_transition_requirements_to_architecture(self):
        """Test valid transition from requirements to architecture."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD\nA simple app",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "requirements", "architecture", state
        )

        assert is_valid is True
        assert error is None

    def test_valid_phase_transition_architecture_to_implementation(self):
        """Test valid transition from architecture to implementation."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD\nA simple app",
            architecture="# Architecture\nSimple design",
            active_phase="architecture",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "architecture", "implementation", state
        )

        assert is_valid is True
        assert error is None

    def test_invalid_phase_transition_missing_prd(self):
        """Test invalid transition to architecture without PRD."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "requirements", "architecture", state
        )

        assert is_valid is False
        assert "Missing required artifacts" in error
        assert "prd" in error

    def test_invalid_phase_transition_missing_architecture(self):
        """Test invalid transition to implementation without architecture."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD\nA simple app",
            active_phase="architecture",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "architecture", "implementation", state
        )

        assert is_valid is False
        assert "Missing required artifacts" in error

    def test_invalid_phase_transition_not_allowed(self):
        """Test invalid phase transition that's not allowed."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "requirements", "testing", state
        )

        assert is_valid is False
        assert "Cannot transition" in error

    def test_invalid_transition_from_complete(self):
        """Test that complete phase has no outgoing transitions."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="complete",
        )

        is_valid, error = StateTransitionValidator.validate_phase_transition(
            "complete", "requirements", state
        )

        assert is_valid is False

    def test_valid_action_for_phase_requirements(self):
        """Test valid action for requirements phase."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "produce_prd", "requirements", state
        )

        assert is_valid is True

    def test_invalid_action_for_phase_requirements(self):
        """Test invalid action for requirements phase."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "write_code", "requirements", state
        )

        assert is_valid is False
        assert "not valid in phase" in error

    def test_duplicate_prd_prevention(self):
        """Test that duplicate PRD production is prevented."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD\nExisting PRD",
            active_phase="requirements",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "produce_prd", "requirements", state
        )

        assert is_valid is False
        assert "already exists" in error

    def test_duplicate_architecture_prevention(self):
        """Test that duplicate architecture design is prevented."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            architecture="# Architecture\nExisting",
            active_phase="architecture",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "design_architecture", "architecture", state
        )

        assert is_valid is False
        assert "already exists" in error

    def test_complete_without_artifacts_fails(self):
        """Test that complete action fails without all artifacts."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="testing",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "complete", "testing", state
        )

        assert is_valid is False
        # The error might be about invalid action for phase or missing artifacts
        assert error is not None

    def test_any_action_allowed_when_waiting_user(self):
        """Test that any action is allowed when waiting for user."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            active_phase="waiting_user",
        )

        is_valid, error = StateTransitionValidator.validate_action_for_phase(
            "write_code", "waiting_user", state
        )

        assert is_valid is True

    def test_state_consistency_valid(self):
        """Test state consistency validation with valid state."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD",
            architecture="# Architecture",
            active_phase="implementation",
        )
        state.conversation.append(
            AgentMessage(agent="user", role="user", content="Build app")
        )

        is_valid, issues = StateTransitionValidator.validate_state_consistency(state)

        assert is_valid is True
        assert len(issues) == 0

    def test_state_consistency_prd_in_requirements_phase(self):
        """Test state consistency detects PRD in requirements phase."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            prd="# PRD",
            active_phase="requirements",
        )

        is_valid, issues = StateTransitionValidator.validate_state_consistency(state)

        assert is_valid is False
        assert any("PRD exists but phase is still 'requirements'" in i for i in issues)

    def test_state_consistency_orphaned_code_files(self):
        """Test state consistency detects code files without architecture."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            code_files={"main.py": "print('hello')"},
            active_phase="implementation",
        )

        is_valid, issues = StateTransitionValidator.validate_state_consistency(state)

        assert is_valid is False
        assert any("without architecture" in i for i in issues)

    def test_state_consistency_tests_without_code(self):
        """Test state consistency detects tests without code files."""
        state = ProjectState(
            session_id="test",
            requirement="Build app",
            tests={"test_main.py": "def test(): pass"},
            active_phase="testing",
        )

        is_valid, issues = StateTransitionValidator.validate_state_consistency(state)

        assert is_valid is False
        assert any("without code files" in i for i in issues)

    def test_phase_transitions_all_valid_paths(self):
        """Test all valid phase transitions."""
        valid_transitions = [
            ("requirements", "architecture"),
            ("requirements", "waiting_user"),
            ("architecture", "implementation"),
            ("architecture", "waiting_user"),
            ("implementation", "testing"),
            ("implementation", "waiting_user"),
            ("testing", "complete"),
            ("testing", "waiting_user"),
            ("testing", "implementation"),  # Can go back for fixes
            ("waiting_user", "requirements"),
            ("waiting_user", "architecture"),
            ("waiting_user", "implementation"),
            ("waiting_user", "testing"),
            ("waiting_user", "complete"),
        ]

        for current, target in valid_transitions:
            state = ProjectState(
                session_id="test",
                requirement="Build app",
                active_phase=current,
            )
            # Add required artifacts for target phase
            if target in ("architecture", "implementation", "testing", "complete"):
                state.prd = "# PRD"
            if target in ("implementation", "testing", "complete"):
                state.architecture = "# Architecture"
            if target in ("testing", "complete"):
                state.code_files = {"main.py": "code"}
            if target == "complete":
                state.tests = {"test_main.py": "test"}

            is_valid, _ = StateTransitionValidator.validate_phase_transition(
                current, target, state
            )
            assert is_valid is True, f"Transition {current} -> {target} should be valid"

    def test_phase_requirements_all_phases(self):
        """Test phase requirements for each phase."""
        state = ProjectState(session_id="test", requirement="Build app")

        # Requirements phase - no requirements
        missing = StateTransitionValidator._check_missing_artifacts(state, [])
        assert len(missing) == 0

        # Architecture phase - needs PRD
        missing = StateTransitionValidator._check_missing_artifacts(state, ["prd"])
        assert missing == ["prd"]
        state.prd = "# PRD"
        missing = StateTransitionValidator._check_missing_artifacts(state, ["prd"])
        assert len(missing) == 0

        # Implementation phase - needs PRD and architecture
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture"]
        )
        assert missing == ["architecture"]
        state.architecture = "# Architecture"
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture"]
        )
        assert len(missing) == 0

        # Testing phase - needs PRD, architecture, and code
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture", "code_files"]
        )
        assert missing == ["code_files"]
        state.code_files = {"main.py": "code"}
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture", "code_files"]
        )
        assert len(missing) == 0

        # Complete phase - needs all artifacts
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture", "code_files", "tests"]
        )
        assert missing == ["tests"]
        state.tests = {"test_main.py": "test"}
        missing = StateTransitionValidator._check_missing_artifacts(
            state, ["prd", "architecture", "code_files", "tests"]
        )
        assert len(missing) == 0
