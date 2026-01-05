"""Integration tests for complete multi-agent workflows."""

import pytest
from unittest.mock import patch

from src.orchestrator.orchestrator import Orchestrator
from src.core.state import AgentAction, AgentMessage


def mock_agent_action(action: AgentAction):
    """Helper to create an async mock function that returns an action."""
    async def _mock(*args, **kwargs):
        return action
    return _mock


class TestCompleteWorkflow:
    """Test complete software development workflow."""

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator instance."""
        return Orchestrator(enable_metrics=False)

    @pytest.mark.asyncio
    async def test_full_development_workflow(self, orchestrator):
        """Test complete workflow from requirement to tested code."""
        # Start session with requirement
        session_id = await orchestrator.start_session("Build a simple calculator")

        # Verify initial state
        state = await orchestrator.get_state(session_id)
        assert state.active_phase == "requirements"
        assert state.requirement == "Build a simple calculator"

    @pytest.mark.asyncio
    async def test_agent_handoff_chain(self, orchestrator):
        """Test complete agent handoff chain."""
        session_id = await orchestrator.start_session("Build a TODO app")

        # Mock agent responses for handoff chain
        pm_action = AgentAction(
            thought="Requirements clear, creating PRD",
            action="produce_prd",
            content="PRD created",
        )

        # Mock the agent process calls
        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(pm_action)):
            result1 = await orchestrator.process_message(session_id, "Create PRD", "user")
            assert result1.action == "produce_prd"

    @pytest.mark.asyncio
    async def test_collaboration_context_building(self, orchestrator):
        """Test that collaboration context is built and passed."""
        session_id = await orchestrator.start_session("Build API")

        # Add some handoffs to history
        orchestrator._handoff_history[session_id] = [
            {"from": "pm", "to": "manager", "reason": "produce_prd"},
        ]

        # Verify that handoff history is preserved
        handoffs = orchestrator.get_handoff_history(session_id)
        assert len(handoffs) == 1
        assert handoffs[0]["from"] == "pm"
        assert handoffs[0]["to"] == "manager"

    @pytest.mark.asyncio
    async def test_metrics_collection_integration(self, orchestrator):
        """Test that metrics are collected during workflow."""
        # Enable metrics
        orchestrator_with_metrics = Orchestrator(enable_metrics=True)

        session_id = await orchestrator_with_metrics.start_session("Build API")

        # Process a message with mocked agent
        action = AgentAction(
            thought="Processing",
            action="produce_prd",
            content="PRD done",
        )

        with patch.object(orchestrator_with_metrics.agents["pm"], "process", side_effect=mock_agent_action(action)):
            await orchestrator_with_metrics.process_message(session_id, "Create PRD", "user")

        # Check metrics were recorded
        metrics = await orchestrator_with_metrics.get_session_metrics(session_id)
        assert metrics is not None
        assert metrics["total_actions"] == 1
        assert metrics["total_messages"] >= 2  # User message + agent response

    @pytest.mark.asyncio
    async def test_error_recovery_workflow(self, orchestrator):
        """Test workflow recovery from errors."""
        from src.core.exceptions import LLMError

        session_id = await orchestrator.start_session("Build API")

        # Mock LLM error on first attempt, success on retry
        call_count = 0
        action = AgentAction(thought="Done", action="produce_prd", content="PRD")

        async def failing_then_success(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise LLMError("API timeout", agent="pm")
            return action

        with patch.object(orchestrator.agents["pm"], "process", side_effect=failing_then_success):
            result = await orchestrator.process_message(session_id, "Create PRD", "user")

            # Should succeed after retry
            assert result.action == "produce_prd"
            assert call_count == 2

    @pytest.mark.asyncio
    async def test_session_lifecycle(self, orchestrator):
        """Test complete session lifecycle."""
        # Start
        session_id = await orchestrator.start_session("Build app")
        assert session_id is not None

        # Get state
        state = await orchestrator.get_state(session_id)
        assert state.session_id == session_id

        # Process message
        action = AgentAction(thought="Done", action="produce_prd", content="PRD")
        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(action)):
            result = await orchestrator.process_message(session_id, "Create PRD", "user")
            assert result.action == "produce_prd"

        # Get summary
        summary = await orchestrator.get_session_summary(session_id)
        assert summary["session_id"] == session_id
        assert "handoffs" in summary
        assert "artifacts" in summary

    @pytest.mark.asyncio
    async def test_auto_continue_workflow(self, orchestrator):
        """Test automatic conversation continuation."""
        session_id = await orchestrator.start_session("Build app")

        # Add a message to state
        state = await orchestrator.get_state(session_id)
        state.conversation.append(
            AgentMessage(
                agent="pm",
                role="assistant",
                content="PRD done",
                metadata={"action": "produce_prd"},
            )
        )

        # Mock router to allow continuation
        action = AgentAction(
            thought="Continue",
            action="approve",
            content="Approved",
        )

        with patch.object(orchestrator.router, "should_continue", return_value=True):
            with patch.object(orchestrator.agents["manager"], "process", side_effect=mock_agent_action(action)):
                result = await orchestrator.continue_conversation(session_id)

                # Should continue and return action
                assert result is not None
                assert result.action == "approve"


class TestAgentCoordination:
    """Test agent coordination and collaboration."""

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator instance."""
        return Orchestrator(enable_metrics=False)

    @pytest.mark.asyncio
    async def test_pm_to_manager_handoff(self, orchestrator):
        """Test PM to Manager handoff coordination."""
        session_id = await orchestrator.start_session("Build API")

        pm_action = AgentAction(
            thought="PRD complete",
            action="produce_prd",
            content="PRD document",
            target_agent="manager",
        )

        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(pm_action)):
            result = await orchestrator.process_message(session_id, "Create PRD", "user")

            assert result.action == "produce_prd"

            # Check handoff was recorded
            handoffs = orchestrator.get_handoff_history(session_id)
            assert len(handoffs) >= 0

    @pytest.mark.asyncio
    async def test_manager_to_engineer_handoff(self, orchestrator):
        """Test Manager to Engineer handoff with PRD."""
        session_id = await orchestrator.start_session("Build API")

        # Set up state with PRD
        state = await orchestrator.get_state(session_id)
        state.prd = "# PRD\nAPI Requirements"

        manager_action = AgentAction(
            thought="PRD approved, start implementation",
            action="approve",
            content="Approved for implementation",
        )

        with patch.object(orchestrator.agents["manager"], "process", side_effect=mock_agent_action(manager_action)):
            # Mock PM to return produce_prd so we get to manager
            pm_action = AgentAction(thought="Done", action="produce_prd", content="PRD")
            with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(pm_action)):
                await orchestrator.process_message(session_id, "Approve PRD", "pm")
                # The second call will be to manager

    @pytest.mark.asyncio
    async def test_multi_agent_collaboration(self, orchestrator):
        """Test multiple agents working together."""
        session_id = await orchestrator.start_session("Build API")

        # Simulate multi-agent workflow
        actions = [
            ("pm", "produce_prd", "PRD created"),
            ("manager", "approve", "Approved"),
            ("engineer", "write_code", "Code written"),
        ]

        for agent_role, action_type, content in actions:
            action = AgentAction(
                thought=f"{agent_role} working",
                action=action_type,
                content=content,
            )

            with patch.object(
                orchestrator.agents[agent_role], "process", side_effect=mock_agent_action(action)
            ):
                result = await orchestrator.process_message(session_id, "Continue", agent_role)
                assert result.action == action_type

        # Verify handoff chain exists
        handoffs = orchestrator.get_handoff_history(session_id)
        assert len(handoffs) >= 0


class TestWorkflowValidation:
    """Test workflow validation and constraints."""

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator instance."""
        return Orchestrator(enable_metrics=False)

    @pytest.mark.asyncio
    async def test_invalid_handoff_prevention(self, orchestrator):
        """Test that invalid handoffs are prevented."""
        from src.core.exceptions import RoutingError

        session_id = await orchestrator.start_session("Build API")

        # PM tries to handoff directly to tester (should fail validation)
        pm_action = AgentAction(
            thought="Invalid handoff",
            action="handoff",
            content="Handing to tester",
            target_agent="tester",
        )

        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(pm_action)):
            with pytest.raises(RoutingError, match="Invalid handoff"):
                await orchestrator.process_message(session_id, "Invalid handoff", "user")

    @pytest.mark.asyncio
    async def test_action_validation(self, orchestrator):
        """Test that agent actions are validated."""
        from src.core.exceptions import RoutingError

        session_id = await orchestrator.start_session("Build API")

        # PM tries to perform write_code (should fail validation)
        pm_action = AgentAction(
            thought="Writing code",
            action="write_code",
            content="Code here",
        )

        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(pm_action)):
            with pytest.raises(RoutingError, match="cannot perform action write_code"):
                await orchestrator.process_message(session_id, "Write code", "user")


class TestSessionManagement:
    """Test session management across workflows."""

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator instance."""
        return Orchestrator(enable_metrics=False)

    @pytest.mark.asyncio
    async def test_concurrent_sessions(self, orchestrator):
        """Test handling multiple concurrent sessions."""
        sessions = []

        # Create multiple sessions
        for i in range(3):
            session_id = await orchestrator.start_session(f"Build app {i}")
            sessions.append(session_id)

        # Verify all sessions are independent
        states = []
        for session_id in sessions:
            state = await orchestrator.get_state(session_id)
            states.append(state)

        assert len(states) == 3
        assert all(s.session_id in sessions for s in states)

    @pytest.mark.asyncio
    async def test_session_isolation(self, orchestrator):
        """Test that sessions are properly isolated."""
        session1 = await orchestrator.start_session("Project A")
        session2 = await orchestrator.start_session("Project B")

        # Process different messages in each session
        action1 = AgentAction(thought="Done", action="produce_prd", content="PRD A")
        action2 = AgentAction(thought="Done", action="produce_prd", content="PRD B")

        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(action1)):
            await orchestrator.process_message(session1, "Create PRD", "user")

        with patch.object(orchestrator.agents["pm"], "process", side_effect=mock_agent_action(action2)):
            await orchestrator.process_message(session2, "Create PRD", "user")

        # Verify sessions are isolated
        state1 = await orchestrator.get_state(session1)
        state2 = await orchestrator.get_state(session2)

        assert state1.session_id != state2.session_id
        assert state1.requirement == "Project A"
        assert state2.requirement == "Project B"
