"""Agents module."""

from src.agents.base import BaseAgent
from src.agents.pm import ProductManagerAgent
from src.agents.manager import TechnicalManagerAgent
from src.agents.engineer import SoftwareEngineerAgent
from src.agents.tester import QATesterAgent
from src.agents.registry import (
    get_agent_metadata,
    get_all_agent_roles,
    get_agent_capabilities,
    can_agent_perform_action,
    get_agents_for_phase,
    get_valid_handoff_targets,
    validate_handoff,
    AGENT_METADATA,
    AgentCapability,
    AgentMetadata,
)
from src.agents.collaboration import (
    CollaborationContext,
    build_collaboration_context,
    get_agent_workflow_status,
    build_agent_handoff_note,
    validate_agent_handoff,
)
from src.agents.metrics import (
    AgentMetrics,
    SessionMetrics,
    MetricsCollector,
    get_metrics_collector,
)

__all__ = [
    "BaseAgent",
    "ProductManagerAgent",
    "TechnicalManagerAgent",
    "SoftwareEngineerAgent",
    "QATesterAgent",
    # Registry exports
    "get_agent_metadata",
    "get_all_agent_roles",
    "get_agent_capabilities",
    "can_agent_perform_action",
    "get_agents_for_phase",
    "get_valid_handoff_targets",
    "validate_handoff",
    "AGENT_METADATA",
    "AgentCapability",
    "AgentMetadata",
    # Collaboration exports
    "CollaborationContext",
    "build_collaboration_context",
    "get_agent_workflow_status",
    "build_agent_handoff_note",
    "validate_agent_handoff",
    # Metrics exports
    "AgentMetrics",
    "SessionMetrics",
    "MetricsCollector",
    "get_metrics_collector",
]
