"""Agent capabilities and metadata registry."""

from typing import Dict, List
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentCapability:
    """Describes an agent's capability."""

    action: str
    description: str
    produces_artifacts: bool
    required_phase: str


@dataclass(frozen=True)
class AgentMetadata:
    """Metadata about an agent."""

    role: str
    name: str
    color: str
    description: str
    capabilities: List[AgentCapability]
    can_initiate: bool  # Can start a conversation
    can_receive_from_user: bool  # Can receive direct user input


# Agent capability definitions
PM_CAPABILITIES = [
    AgentCapability(
        action="clarify",
        description="Ask user questions to clarify requirements",
        produces_artifacts=False,
        required_phase="requirements",
    ),
    AgentCapability(
        action="produce_prd",
        description="Generate Product Requirements Document",
        produces_artifacts=True,
        required_phase="requirements",
    ),
    AgentCapability(
        action="handoff",
        description="Transfer control to another agent",
        produces_artifacts=False,
        required_phase="any",
    ),
]

MANAGER_CAPABILITIES = [
    AgentCapability(
        action="review",
        description="Review artifacts and provide feedback",
        produces_artifacts=False,
        required_phase="any",
    ),
    AgentCapability(
        action="approve",
        description="Approve work for next phase",
        produces_artifacts=False,
        required_phase="any",
    ),
    AgentCapability(
        action="handoff",
        description="Transfer control to another agent",
        produces_artifacts=False,
        required_phase="any",
    ),
    AgentCapability(
        action="complete",
        description="Mark project as complete",
        produces_artifacts=False,
        required_phase="testing",
    ),
]

ENGINEER_CAPABILITIES = [
    AgentCapability(
        action="design_architecture",
        description="Create system architecture document",
        produces_artifacts=True,
        required_phase="architecture",
    ),
    AgentCapability(
        action="write_code",
        description="Generate Python code files",
        produces_artifacts=True,
        required_phase="implementation",
    ),
    AgentCapability(
        action="handoff",
        description="Transfer control to another agent",
        produces_artifacts=False,
        required_phase="any",
    ),
]

TESTER_CAPABILITIES = [
    AgentCapability(
        action="write_tests",
        description="Generate pytest test files",
        produces_artifacts=True,
        required_phase="testing",
    ),
    AgentCapability(
        action="report_issues",
        description="Identify and report bugs",
        produces_artifacts=False,
        required_phase="testing",
    ),
    AgentCapability(
        action="approve",
        description="Approve tests as complete",
        produces_artifacts=False,
        required_phase="testing",
    ),
    AgentCapability(
        action="handoff",
        description="Transfer control to another agent",
        produces_artifacts=False,
        required_phase="any",
    ),
]


# Agent metadata registry
AGENT_METADATA: Dict[str, AgentMetadata] = {
    "pm": AgentMetadata(
        role="pm",
        name="Product Manager",
        color="#3B82F6",
        description="Understands requirements, clarifies ambiguities, and produces PRDs",
        capabilities=PM_CAPABILITIES,
        can_initiate=True,
        can_receive_from_user=True,
    ),
    "manager": AgentMetadata(
        role="manager",
        name="Technical Manager",
        color="#10B981",
        description="Reviews work, coordinates team, ensures quality standards",
        capabilities=MANAGER_CAPABILITIES,
        can_initiate=False,
        can_receive_from_user=False,
    ),
    "engineer": AgentMetadata(
        role="engineer",
        name="Software Engineer",
        color="#F59E0B",
        description="Designs architecture and writes production Python code",
        capabilities=ENGINEER_CAPABILITIES,
        can_initiate=False,
        can_receive_from_user=False,
    ),
    "tester": AgentMetadata(
        role="tester",
        name="QA Tester",
        color="#8B5CF6",
        description="Writes tests, reviews code, and reports issues",
        capabilities=TESTER_CAPABILITIES,
        can_initiate=False,
        can_receive_from_user=False,
    ),
}


def get_agent_metadata(role: str) -> AgentMetadata:
    """Get metadata for an agent role.

    Args:
        role: Agent role identifier

    Returns:
        AgentMetadata for the role

    Raises:
        KeyError: If role is not recognized
    """
    if role not in AGENT_METADATA:
        raise KeyError(f"Unknown agent role: {role}. Valid roles: {list(AGENT_METADATA.keys())}")
    return AGENT_METADATA[role]


def get_all_agent_roles() -> List[str]:
    """Get list of all valid agent roles.

    Returns:
        List of agent role identifiers
    """
    return list(AGENT_METADATA.keys())


def get_agent_capabilities(role: str) -> List[AgentCapability]:
    """Get capabilities for an agent.

    Args:
        role: Agent role identifier

    Returns:
        List of AgentCapability objects
    """
    metadata = get_agent_metadata(role)
    return metadata.capabilities


def can_agent_perform_action(role: str, action: str) -> bool:
    """Check if an agent can perform a specific action.

    Args:
        role: Agent role identifier
        action: Action to check

    Returns:
        True if agent can perform the action
    """
    capabilities = get_agent_capabilities(role)
    return any(c.action == action for c in capabilities)


def get_agents_for_phase(phase: str) -> List[str]:
    """Get agents that can work in a given phase.

    Args:
        phase: Development phase

    Returns:
        List of agent roles that can work in this phase
    """
    agents = []
    for role, metadata in AGENT_METADATA.items():
        for capability in metadata.capabilities:
            if capability.required_phase in (phase, "any"):
                agents.append(role)
                break
    return agents


def get_valid_handoff_targets(from_role: str) -> List[str]:
    """Get valid handoff targets for an agent.

    Args:
        from_role: Agent role to handoff from

    Returns:
        List of valid target agent roles
    """
    # PM can handoff to Manager
    # Manager can handoff to Engineer, Tester, or PM
    # Engineer can handoff to Manager or Tester
    # Tester can handoff to Manager or Engineer
    handoff_map = {
        "pm": ["manager"],
        "manager": ["engineer", "tester", "pm"],
        "engineer": ["manager", "tester"],
        "tester": ["manager", "engineer"],
    }
    return handoff_map.get(from_role, [])


def validate_handoff(from_role: str, to_role: str) -> bool:
    """Validate that a handoff between agents is allowed.

    Args:
        from_role: Source agent role
        to_role: Target agent role

    Returns:
        True if handoff is valid
    """
    valid_targets = get_valid_handoff_targets(from_role)
    return to_role in valid_targets
