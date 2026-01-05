"""Tests for agent collaboration utilities."""


from src.agents.collaboration import (
    CollaborationContext,
    build_collaboration_context,
    get_agent_workflow_status,
    build_agent_handoff_note,
    validate_agent_handoff,
)
from src.core.state import ProjectState


class TestCollaborationContext:
    """Test CollaborationContext class."""

    def test_empty_context(self):
        """Test empty collaboration context."""
        ctx = CollaborationContext()
        assert ctx.agent_contributions == {}
        assert ctx.handoff_chain == []
        assert ctx.artifact_trace == []

    def test_add_contribution(self):
        """Test adding agent contributions."""
        ctx = CollaborationContext()
        ctx.add_contribution("pm", "Created PRD")
        ctx.add_contribution("pm", "Clarified requirements")

        assert "pm" in ctx.agent_contributions
        assert len(ctx.agent_contributions["pm"]) == 2
        assert "Created PRD" in ctx.agent_contributions["pm"]

    def test_add_handoff(self):
        """Test recording handoffs."""
        ctx = CollaborationContext()
        ctx.add_handoff("pm", "manager", "prd_complete")
        ctx.add_handoff("manager", "engineer", "approved")

        assert len(ctx.handoff_chain) == 2
        assert ctx.handoff_chain[0] == ("pm", "manager", "prd_complete")
        assert ctx.handoff_chain[1] == ("manager", "engineer", "approved")

    def test_add_artifact(self):
        """Test recording artifacts."""
        ctx = CollaborationContext()
        ctx.add_artifact("pm", "prd")
        ctx.add_artifact("engineer", "architecture")
        ctx.add_artifact("engineer", "code")

        assert len(ctx.artifact_trace) == 3
        assert ctx.artifact_trace[0][1] == "prd"
        assert ctx.artifact_trace[1][1] == "architecture"
        assert ctx.artifact_trace[2][1] == "code"

    def test_collaboration_summary(self):
        """Test generating collaboration summary with enhanced format."""
        ctx = CollaborationContext()
        ctx.add_contribution("pm", "Created PRD")
        ctx.add_contribution("engineer", "Wrote code")
        ctx.add_artifact("pm", "prd")
        ctx.add_artifact("engineer", "code")
        ctx.add_handoff("pm", "manager", "prd_complete")

        summary = ctx.get_collaboration_summary()

        # New enhanced format with emojis
        assert "### 📋 Workflow History" in summary
        assert "### 📦 Artifacts Timeline" in summary
        assert "### 👥 Detailed Contributions" in summary
        assert "Product Manager" in summary
        assert "Created PRD" in summary
        assert "Software Engineer" in summary
        assert "Wrote code" in summary
        # Artifacts now show full names
        assert "Product Requirements Document" in summary or "prd" in summary.lower()
        assert "Implementation Code" in summary or "code" in summary.lower()


class TestBuildCollaborationContext:
    """Test building collaboration context from state."""

    def test_empty_state(self):
        """Test collaboration context from empty state."""
        state = ProjectState(session_id="test")
        ctx = build_collaboration_context(state, "pm")

        assert len(ctx.agent_contributions) == 0
        assert len(ctx.artifact_trace) == 0

    def test_with_prd(self):
        """Test collaboration context with PRD."""
        state = ProjectState(
            session_id="test",
            prd="# PRD\nBuild a calculator",
        )
        ctx = build_collaboration_context(state, "manager")

        assert ("pm", "prd") in [(a, t) for a, t, _ in ctx.artifact_trace]
        assert "pm" in ctx.agent_contributions
        assert any("Created Product Requirements Document" in c for c in ctx.agent_contributions["pm"])

    def test_with_architecture(self):
        """Test collaboration context with architecture."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture\nSystem design",
        )
        ctx = build_collaboration_context(state, "tester")

        assert ("engineer", "architecture") in [(a, t) for a, t, _ in ctx.artifact_trace]
        assert "engineer" in ctx.agent_contributions

    def test_with_code_files(self):
        """Test collaboration context with code files."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code", "utils.py": "utils"},
        )
        ctx = build_collaboration_context(state, "tester")

        assert ("engineer", "code") in [(a, t) for a, t, _ in ctx.artifact_trace]
        assert "engineer" in ctx.agent_contributions
        assert any("Implemented main.py" in c for c in ctx.agent_contributions["engineer"])
        assert any("Implemented utils.py" in c for c in ctx.agent_contributions["engineer"])

    def test_with_tests(self):
        """Test collaboration context with tests."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
            tests={"test_main.py": "test"},
        )
        ctx = build_collaboration_context(state, "manager")

        assert ("tester", "tests") in [(a, t) for a, t, _ in ctx.artifact_trace]
        assert "tester" in ctx.agent_contributions

    def test_with_handoff_history(self):
        """Test collaboration context with handoff history."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
        )
        handoff_history = [
            {"from": "pm", "to": "manager", "reason": "produce_prd"},
            {"from": "manager", "to": "engineer", "reason": "approve"},
        ]
        ctx = build_collaboration_context(state, "engineer", handoff_history)

        assert len(ctx.handoff_chain) == 2
        assert ctx.handoff_chain[0] == ("pm", "manager", "produce_prd")
        assert ctx.handoff_chain[1] == ("manager", "engineer", "approve")


class TestGetAgentWorkflowStatus:
    """Test getting agent workflow status."""

    def test_pm_status_no_prd(self):
        """Test PM status when PRD not created."""
        state = ProjectState(session_id="test")
        status = get_agent_workflow_status(state, "pm")

        assert "## Product Manager Status" in status
        assert "Pending" in status
        assert "Create PRD" in status

    def test_pm_status_with_prd(self):
        """Test PM status when PRD created."""
        state = ProjectState(session_id="test", prd="# PRD")
        status = get_agent_workflow_status(state, "pm")

        assert "## Product Manager Status" in status
        assert "Completed" in status
        assert "PRD created" in status

    def test_manager_status_all_complete(self):
        """Test Manager status when all artifacts complete."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
            tests={"test_main.py": "test"},
        )
        status = get_agent_workflow_status(state, "manager")

        assert "## Technical Manager Status" in status
        assert "Completed" in status
        assert "All phases reviewed" in status

    def test_manager_status_pending_review(self):
        """Test Manager status with pending reviews."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
        )
        status = get_agent_workflow_status(state, "manager")

        assert "## Technical Manager Status" in status
        assert "Pending" in status
        assert "Review PRD and approve architecture" in status

    def test_engineer_status_pending_implementation(self):
        """Test Engineer status with pending implementation."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
        )
        status = get_agent_workflow_status(state, "engineer")

        assert "## Software Engineer Status" in status
        assert "Pending" in status
        assert "Implement code" in status

    def test_tester_status_with_code_no_tests(self):
        """Test Tester status with code but no tests."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
        )
        status = get_agent_workflow_status(state, "tester")

        assert "## QA Tester Status" in status
        assert "Pending" in status
        assert "Write tests for code files" in status


class TestBuildAgentHandoffNote:
    """Test building handoff notes."""

    def test_pm_to_manager_handoff(self):
        """Test handoff note from PM to Manager."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            active_phase="architecture",
        )
        note = build_agent_handoff_note("pm", "manager", state)

        assert "## Handoff: Product Manager → Technical Manager" in note
        assert "**Current Phase:** architecture" in note
        assert "PRD: ✅ Complete" in note
        assert "Architecture: ❌ Missing" in note
        assert "Technical Manager Status" in note

    def test_manager_to_engineer_handoff(self):
        """Test handoff note from Manager to Engineer."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            active_phase="implementation",
        )
        note = build_agent_handoff_note("manager", "engineer", state)

        assert "## Handoff: Technical Manager → Software Engineer" in note
        assert "PRD: ✅ Complete" in note
        assert "Architecture: ✅ Complete" in note
        assert "Software Engineer Status" in note

    def test_handoff_with_additional_context(self):
        """Test handoff note with additional context."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
        )
        note = build_agent_handoff_note(
            "pm",
            "manager",
            state,
            additional_context="Focus on scalability and performance.",
        )

        assert "## Handoff: Product Manager → Technical Manager" in note
        assert "**Additional Context:**" in note
        assert "Focus on scalability and performance." in note


class TestValidateAgentHandoff:
    """Test handoff validation."""

    def test_pm_to_manager_valid(self):
        """Test PM to Manager handoff is valid."""
        state = ProjectState(session_id="test", prd="# PRD")
        is_valid, error = validate_agent_handoff("pm", "manager", state)

        assert is_valid is True
        assert error is None

    def test_pm_to_non_manager_invalid(self):
        """Test PM to non-manager handoff is invalid."""
        state = ProjectState(session_id="test", prd="# PRD")
        is_valid, error = validate_agent_handoff("pm", "engineer", state)

        assert is_valid is False
        assert "PM can only handoff to manager" in error

    def test_manager_to_engineer_without_prd(self):
        """Test Manager to Engineer without PRD is invalid."""
        state = ProjectState(session_id="test")
        is_valid, error = validate_agent_handoff("manager", "engineer", state)

        assert is_valid is False
        assert "PRD not created" in error

    def test_manager_to_tester_without_code(self):
        """Test Manager to Tester without code is invalid."""
        state = ProjectState(session_id="test", prd="# PRD", architecture="# Architecture")
        is_valid, error = validate_agent_handoff("manager", "tester", state)

        assert is_valid is False
        assert "Code not written" in error

    def test_engineer_to_tester_without_code(self):
        """Test Engineer to Tester without code is invalid."""
        state = ProjectState(session_id="test", prd="# PRD", architecture="# Architecture")
        is_valid, error = validate_agent_handoff("engineer", "tester", state)

        assert is_valid is False
        assert "Code not written yet" in error

    def test_tester_to_manager_without_tests(self):
        """Test Tester to Manager without tests is invalid."""
        state = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
        )
        is_valid, error = validate_agent_handoff("tester", "manager", state)

        assert is_valid is False
        assert "complete tests before handoff" in error

    def test_valid_handoffs(self):
        """Test various valid handoff scenarios."""
        # PM to Manager with PRD
        state1 = ProjectState(session_id="test", prd="# PRD")
        assert validate_agent_handoff("pm", "manager", state1)[0] is True

        # Manager to Engineer with PRD
        state2 = ProjectState(session_id="test", prd="# PRD")
        assert validate_agent_handoff("manager", "engineer", state2)[0] is True

        # Manager to Tester with code
        state3 = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
        )
        assert validate_agent_handoff("manager", "tester", state3)[0] is True

        # Engineer to Manager after architecture
        state4 = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
        )
        assert validate_agent_handoff("engineer", "manager", state4)[0] is True

        # Tester to Engineer for fixes (has tests)
        state5 = ProjectState(
            session_id="test",
            prd="# PRD",
            architecture="# Architecture",
            code_files={"main.py": "code"},
            tests={"test_main.py": "test"},
        )
        assert validate_agent_handoff("tester", "engineer", state5)[0] is True
