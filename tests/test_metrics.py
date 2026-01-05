"""Tests for agent metrics module."""

import pytest
from datetime import datetime, timezone, timedelta

from src.agents.metrics import (
    AgentMetrics,
    SessionMetrics,
    MetricsCollector,
    get_metrics_collector,
)
from src.core.state import AgentMessage, AgentAction


class TestAgentMetrics:
    """Test AgentMetrics dataclass."""

    def test_initial_state(self):
        """Test initial metrics state."""
        metrics = AgentMetrics(role="pm")
        assert metrics.role == "pm"
        assert metrics.message_count == 0
        assert metrics.action_count == 0
        assert metrics.artifacts_created == 0
        assert metrics.handoffs_sent == 0
        assert metrics.handoffs_received == 0
        assert metrics.avg_response_time == 0.0

    def test_record_action(self):
        """Test recording an action."""
        metrics = AgentMetrics(role="engineer")
        action = AgentAction(
            thought="Writing code",
            action="write_code",
            content="Code here",
            file_updates={"main.py": "code content"},
        )

        metrics.record_action(action, 1.5)

        assert metrics.action_count == 1
        assert metrics.actions_taken == {"write_code": 1}
        assert metrics.artifacts_created == 1
        assert metrics.avg_response_time == 1.5
        assert metrics.first_action_time is not None
        assert metrics.last_action_time is not None

    def test_multiple_actions(self):
        """Test recording multiple actions."""
        metrics = AgentMetrics(role="tester")

        action1 = AgentAction(
            thought="Reviewing",
            action="review_code",
            content="Looks good",
        )
        metrics.record_action(action1, 1.0)

        action2 = AgentAction(
            thought="Writing tests",
            action="write_tests",
            content="Test code",
            file_updates={"test_main.py": "test"},
        )
        metrics.record_action(action2, 2.0)

        assert metrics.action_count == 2
        assert metrics.actions_taken == {"review_code": 1, "write_tests": 1}
        assert metrics.artifacts_created == 1
        # Average of 1.0 and 2.0
        assert metrics.avg_response_time == 1.5

    def test_handoff_tracking(self):
        """Test handoff tracking is separate."""
        metrics = AgentMetrics(role="pm")

        # Handoff sent/received are tracked separately, not through record_action
        assert metrics.handoffs_sent == 0
        assert metrics.handoffs_received == 0


class TestSessionMetrics:
    """Test SessionMetrics dataclass."""

    def test_initial_state(self):
        """Test initial session metrics."""
        now = datetime.now(timezone.utc)
        metrics = SessionMetrics(
            session_id="test-123",
            start_time=now,
        )

        assert metrics.session_id == "test-123"
        assert metrics.start_time == now
        assert metrics.end_time is None
        assert metrics.total_messages == 0
        assert metrics.total_actions == 0
        assert metrics.phase_transitions == 0
        assert metrics.final_phase == "requirements"
        assert metrics.is_complete is False

    def test_duration_property(self):
        """Test duration calculation."""
        start = datetime.now(timezone.utc)
        end = start + timedelta(seconds=120)

        metrics = SessionMetrics(
            session_id="test",
            start_time=start,
            end_time=end,
        )

        assert metrics.duration == timedelta(seconds=120)

    def test_duration_none_when_no_end(self):
        """Test duration is None when session hasn't ended."""
        metrics = SessionMetrics(
            session_id="test",
            start_time=datetime.now(timezone.utc),
        )

        assert metrics.duration is None

    def test_completion_rate(self):
        """Test completion rate calculation."""
        metrics = SessionMetrics(
            session_id="test",
            start_time=datetime.now(timezone.utc),
            agent_metrics={
                "pm": AgentMetrics(role="pm", action_count=1),
                "manager": AgentMetrics(role="manager", action_count=1),
            },
        )

        # 2 out of 4 agents contributed (50%)
        assert metrics.completion_rate == 0.5

    def test_completion_rate_empty(self):
        """Test completion rate with no agents."""
        metrics = SessionMetrics(
            session_id="test",
            start_time=datetime.now(timezone.utc),
        )

        assert metrics.completion_rate == 0.0


class TestMetricsCollector:
    """Test MetricsCollector class."""

    @pytest.fixture
    def collector(self):
        """Create a fresh metrics collector for each test."""
        return MetricsCollector()

    def test_start_session(self, collector):
        """Test starting a new session."""
        metrics = collector.start_session("session-1")

        assert metrics.session_id == "session-1"
        assert metrics.start_time is not None
        assert metrics.end_time is None
        assert "session-1" in collector._session_metrics

    def test_record_message(self, collector):
        """Test recording a message."""
        collector.start_session("session-1")

        message = AgentMessage(
            agent="pm",
            role="assistant",
            content="Hello",
        )

        collector.record_message("session-1", message)

        metrics = collector.get_session_metrics("session-1")
        assert metrics.total_messages == 1
        assert "pm" in metrics.agent_metrics
        assert metrics.agent_metrics["pm"].message_count == 1

    def test_record_action(self, collector):
        """Test recording an action."""
        collector.start_session("session-1")

        action = AgentAction(
            thought="PRD done",
            action="produce_prd",
            content="PRD content",
        )

        collector.record_action("session-1", "pm", action, 1.5)

        metrics = collector.get_session_metrics("session-1")
        assert metrics.total_actions == 1
        assert "pm" in metrics.agent_metrics
        assert metrics.agent_metrics["pm"].action_count == 1
        assert metrics.agent_metrics["pm"].avg_response_time == 1.5

    def test_record_phase_transition(self, collector):
        """Test recording a phase transition."""
        collector.start_session("session-1")

        collector.record_phase_transition("session-1", "requirements", "architecture")

        metrics = collector.get_session_metrics("session-1")
        assert metrics.phase_transitions == 1
        assert metrics.final_phase == "architecture"
        assert len(metrics.phase_history) == 1
        assert metrics.phase_history[0][0] == "architecture"

    def test_end_session(self, collector):
        """Test ending a session."""
        collector.start_session("session-1")

        collector.end_session("session-1", is_complete=True)

        metrics = collector.get_session_metrics("session-1")
        assert metrics.end_time is not None
        assert metrics.is_complete is True
        assert metrics.duration is not None

    def test_get_session_summary(self, collector):
        """Test getting session summary."""
        collector.start_session("session-1")

        action = AgentAction(
            thought="Done",
            action="produce_prd",
            content="PRD",
        )
        collector.record_action("session-1", "pm", action, 1.0)

        summary = collector.get_session_summary("session-1")

        assert summary is not None
        assert summary["session_id"] == "session-1"
        assert summary["total_actions"] == 1
        assert summary["is_complete"] is False
        assert len(summary["agents"]) == 1
        assert summary["agents"][0]["role"] == "pm"

    def test_get_agent_summary(self, collector):
        """Test getting agent-specific summary."""
        collector.start_session("session-1")

        action = AgentAction(
            thought="Writing code",
            action="write_code",
            content="Code",
            file_updates={"main.py": "code"},
        )
        collector.record_action("session-1", "engineer", action, 2.5)

        summary = collector.get_agent_summary("session-1", "engineer")

        assert summary is not None
        assert summary["role"] == "engineer"
        assert summary["agent"] == "Software Engineer"
        assert summary["actions_taken"] == 1
        assert summary["artifacts_created"] == 1
        assert summary["avg_response_time"] == 2.5
        assert summary["color"] == "#F59E0B"

    def test_get_global_metrics(self, collector):
        """Test getting global metrics."""
        collector.start_session("session-1")
        collector.start_session("session-2")

        action = AgentAction(thought="Done", action="produce_prd", content="PRD")
        collector.record_action("session-1", "pm", action)

        collector.end_session("session-1", is_complete=True)

        global_metrics = collector.get_global_metrics()

        assert global_metrics["total_sessions"] == 2
        assert global_metrics["active_sessions"] == 1  # session-2 still active
        assert global_metrics["completed_sessions"] == 1
        assert global_metrics["completion_rate"] == 0.5
        assert global_metrics["total_actions"] == 1

    def test_clear_session(self, collector):
        """Test clearing a session."""
        collector.start_session("session-1")
        assert "session-1" in collector._session_metrics

        collector.clear_session("session-1")
        assert "session-1" not in collector._session_metrics


class TestGlobalMetricsCollector:
    """Test global metrics collector singleton."""

    def test_get_metrics_collector_singleton(self):
        """Test that get_metrics_collector returns same instance."""
        collector1 = get_metrics_collector()
        collector2 = get_metrics_collector()

        assert collector1 is collector2

    def test_metrics_persist_across_calls(self):
        """Test that metrics persist across different calls."""
        collector = get_metrics_collector()

        session_id = "test-persistence"
        collector.start_session(session_id)

        # Get a new instance - should be the same
        collector2 = get_metrics_collector()
        metrics = collector2.get_session_metrics(session_id)

        assert metrics is not None
        assert metrics.session_id == session_id

        # Cleanup
        collector.clear_session(session_id)
