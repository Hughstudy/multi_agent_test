"""Tests for the high-priority improvements made to the multi-agent system."""

import pytest
from unittest.mock import Mock, AsyncMock
from pydantic import ValidationError

from src.agents.pm import ProductManagerAgent
from src.core.state import AgentMessage, AgentAction, ProjectState
from src.core.exceptions import LLMError
from src.llm.client import LLMClient
from src.orchestrator.router import Router


class TestContextBuildingRefactor:
    """Test the refactored context building methods in BaseAgent."""

    @pytest.fixture
    def agent(self):
        """Create a PM agent for testing."""
        mock_llm = Mock(spec=LLMClient)
        return ProductManagerAgent(mock_llm)

    @pytest.fixture
    def state(self):
        """Create a sample project state."""
        return ProjectState(
            session_id="test-session",
            requirement="Build a todo app",
            prd="Sample PRD content",
            active_phase="requirements",
        )

    def test_build_system_section(self, agent):
        """Test _build_system_section returns formatted system prompt."""
        section = agent._build_system_section()
        assert section.startswith("<system>")
        assert section.endswith("</system>")
        assert "Product Manager" in section

    def test_build_task_section(self, agent):
        """Test _build_task_section returns formatted task."""
        task = "Please create a PRD"
        section = agent._build_task_section(task)
        assert section.startswith("\n<task>")
        assert section.endswith("</task>")
        assert task in section

    def test_build_state_section_with_state(self, agent, state):
        """Test _build_state_section with relevant state."""
        section = agent._build_state_section(state)
        assert section.startswith("\n<state>")
        assert section.endswith("</state>")
        assert "requirement" in section or "prd" in section

    def test_build_state_section_empty(self, agent):
        """Test _build_state_section returns empty for irrelevant state."""
        # Create an agent that returns empty relevant state
        agent.get_role = Mock(return_value="unknown")
        state = ProjectState(
            session_id="test", requirement="test", active_phase="requirements"
        )
        section = agent._build_state_section(state)
        assert section == ""

    def test_build_conversation_section_with_history(self, agent):
        """Test _build_conversation_section with messages."""
        history = [
            AgentMessage(agent="user", role="user", content="Hello"),
            AgentMessage(agent="pm", role="assistant", content="Hi there"),
        ]
        section = agent._build_conversation_section(history)
        assert section.startswith("\n<conversation>")
        assert section.endswith("</conversation>")
        assert "user: Hello" in section
        assert "pm: Hi there" in section

    def test_build_conversation_section_empty(self, agent):
        """Test _build_conversation_section with no history."""
        section = agent._build_conversation_section([])
        assert section == ""

    def test_build_collaboration_section_with_context(self, agent):
        """Test _build_collaboration_section with collaboration context."""
        collab_ctx = "### Team Collaboration\nPM created PRD"
        section = agent._build_collaboration_section(collab_ctx)
        assert section.startswith("\n<collaboration>")
        assert section.endswith("</collaboration>")
        assert "Team Collaboration Context" in section
        assert "Build on your teammates' work" in section
        assert collab_ctx in section

    def test_build_collaboration_section_empty(self, agent):
        """Test _build_collaboration_section with no context."""
        section = agent._build_collaboration_section(None)
        assert section == ""

    def test_build_context_filters_empty_sections(self, agent, state):
        """Test _build_context filters out empty sections."""
        context = agent._build_context(
            state=state,
            conversation_history=[],  # Empty history
            task="Test task",
            collaboration_context=None,  # No collaboration
        )
        # Should not have empty conversation or collaboration sections
        assert "\n\n\n" not in context  # No triple newlines from empty sections


class TestErrorRecoveryStrategies:
    """Test context-aware error recovery in BaseAgent."""

    @pytest.fixture
    def agent(self):
        """Create a PM agent for testing."""
        mock_llm = Mock(spec=LLMClient)
        return ProductManagerAgent(mock_llm)

    @pytest.fixture
    def state(self):
        """Create a sample project state."""
        return ProjectState(
            session_id="test-session",
            requirement="Build a todo app",
            active_phase="requirements",
        )

    def test_create_retry_action_llm_error(self, agent, state):
        """Test _create_retry_action creates appropriate retry action."""
        error = LLMError("API timeout", attempt=2)
        action = agent._create_retry_action(error, state)

        assert action.action == "clarify"
        assert "API issue" in action.content
        assert "attempt 2" in action.content
        assert "try your request again" in action.content
        assert "API timeout" in action.thought

    def test_create_retry_action_without_attempt(self, agent, state):
        """Test _create_retry_action without attempt number."""
        error = LLMError("Service unavailable")
        action = agent._create_retry_action(error, state)

        assert action.action == "clarify"
        assert "API issue" in action.content
        # Should not mention attempt if not provided
        assert "attempt" not in action.content.lower() or "attempt " not in action.content

    def test_create_clarification_action_validation_error(self, agent, state):
        """Test _create_clarification_action for validation errors."""
        error = ValidationError.from_exception_data(
            "TestModel",
            [{"type": "missing", "loc": ("field",), "msg": "Field required"}],
        )
        action = agent._create_clarification_action(error, state)

        assert action.action == "clarify"
        assert "trouble understanding" in action.content
        assert "rephrase" in action.content or "provide more specific details" in action.content
        assert "validation failed" in action.thought.lower()

    def test_create_escalation_action_unknown_error(self, agent, state):
        """Test _create_escalation_action for unknown errors."""
        error = RuntimeError("Something went wrong")
        action = agent._create_escalation_action(error, state)

        assert action.action == "handoff"
        assert action.target_agent == "manager"
        assert "unexpected issue" in action.content
        assert "RuntimeError" in action.content
        assert "RuntimeError" in action.thought

    @pytest.mark.asyncio
    async def test_process_with_llm_error(self, agent, state):
        """Test process() handles LLMError with retry action."""
        agent.llm_client.structured_completion = AsyncMock(
            side_effect=LLMError("API timeout", attempt=1)
        )

        action = await agent.process("Test message", state, [])

        assert action.action == "clarify"
        assert "API issue" in action.content

    @pytest.mark.asyncio
    async def test_process_with_validation_error(self, agent, state):
        """Test process() handles ValidationError with clarification."""
        # Simulate LLM returning invalid response that fails validation
        agent.llm_client.structured_completion = AsyncMock(
            side_effect=ValidationError.from_exception_data(
                "AgentAction",
                [{"type": "missing", "loc": ("action",), "msg": "Field required"}],
            )
        )

        action = await agent.process("Test message", state, [])

        assert action.action == "clarify"
        assert "trouble understanding" in action.content

    @pytest.mark.asyncio
    async def test_process_with_unknown_error(self, agent, state):
        """Test process() handles unknown errors with escalation."""
        agent.llm_client.structured_completion = AsyncMock(
            side_effect=RuntimeError("Unexpected error")
        )

        action = await agent.process("Test message", state, [])

        assert action.action == "handoff"
        assert action.target_agent == "manager"
        assert "unexpected issue" in action.content


class TestIntelligentRouting:
    """Test intelligent state-aware routing patterns."""

    @pytest.fixture
    def router(self):
        """Create a router for testing."""
        return Router()

    @pytest.fixture
    def state(self):
        """Create a sample project state."""
        return ProjectState(
            session_id="test-session",
            requirement="Build a todo app",
            prd="Sample PRD",
            architecture="Sample architecture",
            active_phase="implementation",
        )

    def test_detect_ping_pong_pattern(self, router):
        """Test detecting ping-pong pattern between agents."""
        history = [
            AgentMessage(agent="engineer", role="assistant", content="Done"),
            AgentMessage(agent="manager", role="assistant", content="Revise"),
            AgentMessage(agent="engineer", role="assistant", content="Revised"),
            AgentMessage(agent="manager", role="assistant", content="Revise again"),
            AgentMessage(agent="engineer", role="assistant", content="Re-revised"),
            AgentMessage(agent="manager", role="assistant", content="One more time"),
        ]

        ping_pong = router.detect_ping_pong(history)

        assert ping_pong is not None
        assert set(ping_pong) == {"engineer", "manager"}

    def test_detect_ping_pong_no_pattern(self, router):
        """Test no ping-pong detection with varied agents."""
        history = [
            AgentMessage(agent="pm", role="assistant", content="PRD created"),
            AgentMessage(agent="manager", role="assistant", content="Approved"),
            AgentMessage(agent="engineer", role="assistant", content="Architecture done"),
            AgentMessage(agent="tester", role="assistant", content="Tests written"),
        ]

        ping_pong = router.detect_ping_pong(history)

        assert ping_pong is None

    def test_detect_ping_pong_insufficient_history(self, router):
        """Test no ping-pong with short history."""
        history = [
            AgentMessage(agent="pm", role="assistant", content="Hello"),
            AgentMessage(agent="manager", role="assistant", content="Hi"),
        ]

        ping_pong = router.detect_ping_pong(history)

        assert ping_pong is None

    def test_detect_blocked_progress_with_many_clarifications(self, router):
        """Test detecting blocked progress with excessive clarifications."""
        history = []
        for i in range(10):
            history.append(
                AgentMessage(
                    agent="pm",
                    role="assistant",
                    content=f"Question {i}",
                    metadata={"action": "clarify"},
                )
            )

        is_blocked = router.detect_blocked_progress(history)

        assert is_blocked is True

    def test_detect_blocked_progress_with_many_handoffs(self, router):
        """Test detecting blocked progress with excessive handoffs."""
        history = []
        agents = ["pm", "manager", "engineer", "tester"]
        for i in range(10):
            history.append(
                AgentMessage(
                    agent=agents[i % 4],
                    role="assistant",
                    content=f"Handoff {i}",
                    metadata={"action": "handoff"},
                )
            )

        is_blocked = router.detect_blocked_progress(history)

        assert is_blocked is True

    def test_detect_blocked_progress_normal_workflow(self, router):
        """Test no blocked progress detection in normal workflow."""
        history = [
            AgentMessage(agent="pm", role="assistant", content="PRD", metadata={"action": "produce_prd"}),
            AgentMessage(agent="manager", role="assistant", content="Approved", metadata={"action": "approve"}),
            AgentMessage(
                agent="engineer", role="assistant", content="Architecture", metadata={"action": "design_architecture"}
            ),
            AgentMessage(agent="manager", role="assistant", content="Approved", metadata={"action": "approve"}),
            AgentMessage(agent="engineer", role="assistant", content="Code", metadata={"action": "write_code"}),
            AgentMessage(agent="tester", role="assistant", content="Tests", metadata={"action": "write_tests"}),
        ]

        is_blocked = router.detect_blocked_progress(history)

        assert is_blocked is False

    def test_detect_blocked_progress_insufficient_history(self, router):
        """Test no blocked progress with short history."""
        history = [
            AgentMessage(agent="pm", role="assistant", content="Start", metadata={"action": "clarify"}),
        ]

        is_blocked = router.detect_blocked_progress(history)

        assert is_blocked is False

    def test_determine_next_agent_with_context_prevents_ping_pong(self, router, state):
        """Test routing prevents ping-pong by escalating to manager."""
        # Create ping-pong history
        history = [
            AgentMessage(agent="engineer", role="assistant", content="Done"),
            AgentMessage(agent="tester", role="assistant", content="Issues found"),
            AgentMessage(agent="engineer", role="assistant", content="Fixed"),
            AgentMessage(agent="tester", role="assistant", content="More issues"),
        ]

        action = AgentAction(
            thought="Handoff to tester",
            action="handoff",
            content="Please test",
            target_agent="tester",
        )

        next_agent = router.determine_next_agent_with_context(
            current_agent="engineer",
            action=action,
            state=state,
            conversation_history=history,
        )

        # Should escalate to manager instead of continuing ping-pong
        assert next_agent == "manager"

    def test_determine_next_agent_with_context_escalates_blocked(self, router, state):
        """Test routing escalates to manager when progress is blocked."""
        # Create blocked progress history
        history = []
        for i in range(10):
            history.append(
                AgentMessage(
                    agent="engineer",
                    role="assistant",
                    content=f"Clarification {i}",
                    metadata={"action": "clarify"},
                )
            )

        action = AgentAction(
            thought="Handoff to tester",
            action="handoff",
            content="Please test",
            target_agent="tester",
        )

        next_agent = router.determine_next_agent_with_context(
            current_agent="engineer",
            action=action,
            state=state,
            conversation_history=history,
        )

        # Should escalate to manager due to blocked progress
        assert next_agent == "manager"

    def test_determine_next_agent_with_context_normal_routing(self, router, state):
        """Test routing works normally without patterns."""
        history = [
            AgentMessage(agent="pm", role="assistant", content="PRD created"),
            AgentMessage(agent="manager", role="assistant", content="Approved"),
        ]

        action = AgentAction(
            thought="Approve",
            action="approve",
            content="Looks good",
        )

        next_agent = router.determine_next_agent_with_context(
            current_agent="manager",
            action=action,
            state=state,
            conversation_history=history,
        )

        # Should follow normal routing (manager approve with architecture → engineer)
        assert next_agent == "engineer"

    def test_determine_next_agent_with_context_without_history(self, router, state):
        """Test routing falls back to standard logic without history."""
        action = AgentAction(
            thought="Approve",
            action="approve",
            content="Looks good",
        )

        next_agent = router.determine_next_agent_with_context(
            current_agent="manager",
            action=action,
            state=state,
            conversation_history=None,  # No history
        )

        # Should use standard routing
        assert next_agent == "engineer"
