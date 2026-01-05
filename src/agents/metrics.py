"""Agent metrics and analytics module."""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field
from collections import defaultdict

from src.core.state import AgentMessage, AgentAction
from src.agents.registry import get_agent_metadata, get_all_agent_roles

logger = logging.getLogger(__name__)


@dataclass
class AgentMetrics:
    """Metrics for a single agent."""

    role: str
    message_count: int = 0
    action_count: int = 0
    total_tokens_used: int = 0
    avg_response_time: float = 0.0
    actions_taken: Dict[str, int] = field(default_factory=dict)
    artifacts_created: int = 0
    handoffs_sent: int = 0
    handoffs_received: int = 0
    first_action_time: Optional[datetime] = None
    last_action_time: Optional[datetime] = None

    def record_action(self, action: AgentAction, response_time: float) -> None:
        """Record an action taken by this agent.

        Args:
            action: The action taken
            response_time: Time taken to process (seconds)
        """
        self.action_count += 1
        self.actions_taken[action.action] = self.actions_taken.get(action.action, 0) + 1

        if self.first_action_time is None:
            self.first_action_time = datetime.now(timezone.utc)
        self.last_action_time = datetime.now(timezone.utc)

        # Update average response time
        if self.avg_response_time == 0:
            self.avg_response_time = response_time
        else:
            self.avg_response_time = (self.avg_response_time + response_time) / 2

        # Count artifacts created
        if action.file_updates:
            self.artifacts_created += len(action.file_updates)


@dataclass
class SessionMetrics:
    """Metrics for a complete session."""

    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_messages: int = 0
    total_actions: int = 0
    phase_transitions: int = 0
    final_phase: str = "requirements"
    is_complete: bool = False
    agent_metrics: Dict[str, AgentMetrics] = field(default_factory=dict)
    phase_history: List[tuple[str, datetime]] = field(default_factory=list)

    @property
    def duration(self) -> Optional[timedelta]:
        """Get session duration."""
        if self.end_time and self.start_time:
            return self.end_time - self.start_time
        return None

    @property
    def completion_rate(self) -> float:
        """Get session completion rate (0.0 to 1.0)."""
        if not self.agent_metrics:
            return 0.0

        # Count agents that contributed
        contributing_agents = sum(
            1 for m in self.agent_metrics.values() if m.action_count > 0
        )
        return contributing_agents / len(get_all_agent_roles())


class MetricsCollector:
    """Collects and analyzes agent metrics."""

    def __init__(self):
        """Initialize metrics collector."""
        self._session_metrics: Dict[str, SessionMetrics] = {}
        self._global_metrics: Dict[str, Any] = {
            "total_sessions": 0,
            "total_messages": 0,
            "total_actions": 0,
            "completed_sessions": 0,
            "agent_usage": defaultdict(int),
        }

    def start_session(self, session_id: str) -> SessionMetrics:
        """Start tracking a new session.

        Args:
            session_id: Session identifier

        Returns:
            SessionMetrics for the new session
        """
        metrics = SessionMetrics(
            session_id=session_id,
            start_time=datetime.now(timezone.utc),
        )
        self._session_metrics[session_id] = metrics
        self._global_metrics["total_sessions"] += 1
        return metrics

    def record_message(self, session_id: str, message: AgentMessage) -> None:
        """Record a message in the session.

        Args:
            session_id: Session identifier
            message: Message to record
        """
        if session_id not in self._session_metrics:
            return

        metrics = self._session_metrics[session_id]
        metrics.total_messages += 1
        self._global_metrics["total_messages"] += 1

        if message.agent != "user":
            # Initialize agent metrics if needed
            if message.agent not in metrics.agent_metrics:
                metrics.agent_metrics[message.agent] = AgentMetrics(role=message.agent)
            metrics.agent_metrics[message.agent].message_count += 1
            self._global_metrics["agent_usage"][message.agent] += 1

    def record_action(
        self,
        session_id: str,
        agent: str,
        action: AgentAction,
        response_time: float = 0.0,
    ) -> None:
        """Record an action taken by an agent.

        Args:
            session_id: Session identifier
            agent: Agent role
            action: Action taken
            response_time: Time taken to process (seconds)
        """
        if session_id not in self._session_metrics:
            return

        metrics = self._session_metrics[session_id]
        metrics.total_actions += 1
        self._global_metrics["total_actions"] += 1

        # Initialize agent metrics if needed
        if agent not in metrics.agent_metrics:
            metrics.agent_metrics[agent] = AgentMetrics(role=agent)

        agent_metrics = metrics.agent_metrics[agent]
        agent_metrics.record_action(action, response_time)

        # Track handoffs
        if action.action == "handoff" and action.target_agent:
            agent_metrics.handoffs_sent += 1
            if action.target_agent not in metrics.agent_metrics:
                metrics.agent_metrics[action.target_agent] = AgentMetrics(role=action.target_agent)
            metrics.agent_metrics[action.target_agent].handoffs_received += 1

    def record_phase_transition(
        self, session_id: str, old_phase: str, new_phase: str
    ) -> None:
        """Record a phase transition.

        Args:
            session_id: Session identifier
            old_phase: Previous phase
            new_phase: New phase
        """
        if session_id not in self._session_metrics:
            return

        metrics = self._session_metrics[session_id]
        metrics.phase_transitions += 1
        metrics.final_phase = new_phase
        metrics.phase_history.append((new_phase, datetime.now(timezone.utc)))

    def end_session(self, session_id: str, is_complete: bool = False) -> None:
        """End a session and calculate final metrics.

        Args:
            session_id: Session identifier
            is_complete: Whether session completed successfully
        """
        if session_id not in self._session_metrics:
            return

        metrics = self._session_metrics[session_id]
        metrics.end_time = datetime.now(timezone.utc)
        metrics.is_complete = is_complete

        if is_complete:
            self._global_metrics["completed_sessions"] += 1

    def get_session_metrics(self, session_id: str) -> Optional[SessionMetrics]:
        """Get metrics for a specific session.

        Args:
            session_id: Session identifier

        Returns:
            SessionMetrics or None if not found
        """
        return self._session_metrics.get(session_id)

    def get_agent_summary(self, session_id: str, agent_role: str) -> Optional[Dict[str, Any]]:
        """Get summary for a specific agent in a session.

        Args:
            session_id: Session identifier
            agent_role: Agent role

        Returns:
            Summary dict or None if not found
        """
        metrics = self.get_session_metrics(session_id)
        if not metrics or agent_role not in metrics.agent_metrics:
            return None

        agent_metrics = metrics.agent_metrics[agent_role]
        metadata = get_agent_metadata(agent_role)

        return {
            "agent": metadata.name,
            "role": agent_role,
            "color": metadata.color,
            "actions_taken": agent_metrics.action_count,
            "messages_sent": agent_metrics.message_count,
            "artifacts_created": agent_metrics.artifacts_created,
            "handoffs_sent": agent_metrics.handoffs_sent,
            "handoffs_received": agent_metrics.handoffs_received,
            "avg_response_time": agent_metrics.avg_response_time,
            "actions_breakdown": agent_metrics.actions_taken,
            "first_action": agent_metrics.first_action_time.isoformat() if agent_metrics.first_action_time else None,
            "last_action": agent_metrics.last_action_time.isoformat() if agent_metrics.last_action_time else None,
        }

    def get_session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive summary for a session.

        Args:
            session_id: Session identifier

        Returns:
            Summary dict or None if not found
        """
        metrics = self.get_session_metrics(session_id)
        if not metrics:
            return None

        return {
            "session_id": metrics.session_id,
            "start_time": metrics.start_time.isoformat(),
            "end_time": metrics.end_time.isoformat() if metrics.end_time else None,
            "duration_seconds": metrics.duration.total_seconds() if metrics.duration else None,
            "total_messages": metrics.total_messages,
            "total_actions": metrics.total_actions,
            "phase_transitions": metrics.phase_transitions,
            "final_phase": metrics.final_phase,
            "is_complete": metrics.is_complete,
            "completion_rate": metrics.completion_rate,
            "phase_history": [(p, t.isoformat()) for p, t in metrics.phase_history],
            "agents": [
                self.get_agent_summary(session_id, role)
                for role in metrics.agent_metrics.keys()
            ],
        }

    def get_global_metrics(self) -> Dict[str, Any]:
        """Get global metrics across all sessions.

        Returns:
            Global metrics dict
        """
        active_sessions = sum(
            1 for m in self._session_metrics.values() if m.end_time is None
        )

        avg_session_duration = None
        completed_sessions = [
            m for m in self._session_metrics.values() if m.end_time is not None
        ]
        if completed_sessions:
            total_duration = sum(
                (m.duration.total_seconds() or 0)
                for m in completed_sessions
            )
            avg_session_duration = total_duration / len(completed_sessions)

        completion_rate = (
            self._global_metrics["completed_sessions"] /
            self._global_metrics["total_sessions"]
            if self._global_metrics["total_sessions"] > 0
            else 0.0
        )

        return {
            "total_sessions": self._global_metrics["total_sessions"],
            "active_sessions": active_sessions,
            "completed_sessions": self._global_metrics["completed_sessions"],
            "completion_rate": completion_rate,
            "total_messages": self._global_metrics["total_messages"],
            "total_actions": self._global_metrics["total_actions"],
            "avg_session_duration_seconds": avg_session_duration,
            "agent_usage": dict(self._global_metrics["agent_usage"]),
        }

    def clear_session(self, session_id: str) -> None:
        """Clear metrics for a session.

        Args:
            session_id: Session identifier
        """
        if session_id in self._session_metrics:
            del self._session_metrics[session_id]


# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector instance.

    Returns:
        MetricsCollector singleton instance
    """
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector
