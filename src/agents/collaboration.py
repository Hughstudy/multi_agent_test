"""Agent collaboration and coordination utilities."""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone

from src.core.state import ProjectState
from src.agents.registry import get_agent_metadata

logger = logging.getLogger(__name__)


class CollaborationContext:
    """Context about agent collaboration and handoffs."""

    def __init__(self):
        """Initialize collaboration context."""
        self.agent_contributions: Dict[str, List[str]] = {}
        self.handoff_chain: List[tuple[str, str, str]] = []  # (from, to, reason)
        self.artifact_trace: List[
            tuple[str, str, datetime]
        ] = []  # (agent, artifact_type, timestamp)

    def add_contribution(self, agent: str, contribution: str) -> None:
        """Record agent contribution.

        Args:
            agent: Agent role
            contribution: Description of contribution
        """
        if agent not in self.agent_contributions:
            self.agent_contributions[agent] = []
        self.agent_contributions[agent].append(contribution)

    def add_handoff(self, from_agent: str, to_agent: str, reason: str) -> None:
        """Record handoff between agents.

        Args:
            from_agent: Source agent
            to_agent: Target agent
            reason: Reason for handoff
        """
        self.handoff_chain.append((from_agent, to_agent, reason))

    def add_artifact(self, agent: str, artifact_type: str) -> None:
        """Record artifact creation.

        Args:
            agent: Agent that created the artifact
            artifact_type: Type of artifact (prd, architecture, code, tests)
        """
        self.artifact_trace.append((agent, artifact_type, datetime.now(timezone.utc)))

    def get_collaboration_summary(self) -> str:
        """Get enhanced summary of collaboration with actionable context.

        Returns:
            Formatted summary string with rich collaboration details
        """
        lines = []

        # Add workflow overview
        if self.handoff_chain:
            lines.append("### 📋 Workflow History")
            lines.append("Recent agent handoffs:")
            # Show last 5 handoffs for brevity
            recent_handoffs = self.handoff_chain[-5:]
            for i, (from_agent, to_agent, reason) in enumerate(recent_handoffs, 1):
                # Skip user in collaboration display
                if from_agent == "user" or to_agent == "user":
                    continue
                try:
                    from_meta = get_agent_metadata(from_agent)
                    to_meta = get_agent_metadata(to_agent)
                    lines.append(f"  {i}. {from_meta.name} → {to_meta.name} (action: {reason})")
                except KeyError:
                    # Skip if agent role not recognized (e.g., "user")
                    continue
            lines.append("")

        # Add artifact timeline
        if self.artifact_trace:
            lines.append("### 📦 Artifacts Timeline")
            lines.append("Deliverables created by team:")
            for agent, artifact_type, timestamp in self.artifact_trace:
                metadata = get_agent_metadata(agent)
                # Make artifact type more readable
                artifact_display = {
                    "prd": "Product Requirements Document",
                    "architecture": "System Architecture Design",
                    "code": "Implementation Code",
                    "tests": "Test Suite",
                }.get(artifact_type, artifact_type.upper())
                lines.append(f"  - {artifact_display}")
                lines.append(f"    Created by: {metadata.name} ({metadata.role})")
                lines.append(f"    Time: {timestamp.strftime('%H:%M:%S')}")
            lines.append("")

        # Add detailed contributions
        if self.agent_contributions:
            lines.append("### 👥 Detailed Contributions")
            for agent, contributions in self.agent_contributions.items():
                metadata = get_agent_metadata(agent)
                lines.append(f"\n**{metadata.name}** ({metadata.role}):")
                for contribution in contributions:
                    lines.append(f"  ✓ {contribution}")

        if not lines:
            return "No collaboration history yet. You're starting fresh!"

        return "\n".join(lines)


def build_collaboration_context(
    state: ProjectState,
    current_agent: str,
    handoff_history: Optional[List[dict]] = None,
) -> CollaborationContext:
    """Build collaboration context from project state.

    Args:
        state: Current project state
        current_agent: Agent requesting context
        handoff_history: Optional handoff history from orchestrator

    Returns:
        CollaborationContext with collaboration information
    """
    ctx = CollaborationContext()

    # Process handoff history
    if handoff_history:
        for handoff in handoff_history:
            from_agent = handoff.get("from")
            to_agent = handoff.get("to")
            reason = handoff.get("reason", "handoff")
            if from_agent and to_agent:
                ctx.add_handoff(from_agent, to_agent, reason)

    # Record artifacts with creating agents
    if state.prd:
        ctx.add_artifact("pm", "prd")
        ctx.add_contribution("pm", "Created Product Requirements Document")

    if state.architecture:
        ctx.add_artifact("engineer", "architecture")
        ctx.add_contribution("engineer", "Designed system architecture")

    if state.code_files:
        ctx.add_artifact("engineer", "code")
        for filepath in state.code_files.keys():
            ctx.add_contribution("engineer", f"Implemented {filepath}")

    if state.tests:
        ctx.add_artifact("tester", "tests")
        for filepath in state.tests.keys():
            ctx.add_contribution("tester", f"Created tests for {filepath}")

    return ctx


def get_agent_workflow_status(state: ProjectState, agent_role: str) -> str:
    """Get workflow status for an agent.

    Args:
        state: Current project state
        agent_role: Agent role to get status for

    Returns:
        Status description string
    """
    metadata = get_agent_metadata(agent_role)

    # Determine what's been completed
    completed = []
    pending = []

    if agent_role == "pm":
        if state.prd:
            completed.append("PRD created")
        else:
            pending.append("Create PRD")

    elif agent_role == "manager":
        if state.prd and state.architecture and state.code_files and state.tests:
            completed.append("All phases reviewed")
        if state.prd and not state.architecture:
            pending.append("Review PRD and approve architecture")
        if state.code_files and not state.tests:
            pending.append("Review code and approve testing")

    elif agent_role == "engineer":
        if state.architecture:
            completed.append("Architecture designed")
        if state.code_files:
            completed.append(f"Code written ({len(state.code_files)} files)")
        if state.prd and not state.architecture:
            pending.append("Design architecture")
        if state.architecture and not state.code_files:
            pending.append("Implement code")

    elif agent_role == "tester":
        if state.tests:
            completed.append(f"Tests created ({len(state.tests)} files)")
        if state.code_files and not state.tests:
            pending.append("Write tests for code files")
        if state.tests:
            pending.append("Review test coverage")

    status_lines = [f"## {metadata.name} Status"]
    if completed:
        status_lines.append("\n### Completed")
        for item in completed:
            status_lines.append(f"- ✅ {item}")
    if pending:
        status_lines.append("\n### Pending")
        for item in pending:
            status_lines.append(f"- ⏳ {item}")

    return "\n".join(status_lines)


def build_agent_handoff_note(
    from_agent: str,
    to_agent: str,
    state: ProjectState,
    additional_context: Optional[str] = None,
) -> str:
    """Build a handoff note between agents.

    Args:
        from_agent: Source agent
        to_agent: Target agent
        state: Current project state
        additional_context: Optional additional context

    Returns:
        Formatted handoff note
    """
    from_meta = get_agent_metadata(from_agent)
    to_meta = get_agent_metadata(to_agent)

    lines = [
        f"## Handoff: {from_meta.name} → {to_meta.name}",
        "",
        f"**Current Phase:** {state.active_phase}",
        "",
    ]

    # Add artifact status
    lines.append("**Artifacts Status:**")
    lines.append(f"- PRD: {'✅ Complete' if state.prd else '❌ Missing'}")
    lines.append(f"- Architecture: {'✅ Complete' if state.architecture else '❌ Missing'}")
    lines.append(f"- Code: {'✅ Complete' if state.code_files else '❌ Missing'}")
    lines.append(f"- Tests: {'✅ Complete' if state.tests else '❌ Missing'}")

    # Add workflow status for target agent
    lines.append("")
    lines.append(get_agent_workflow_status(state, to_agent))

    if additional_context:
        lines.append("")
        lines.append("**Additional Context:**")
        lines.append(additional_context)

    return "\n".join(lines)


def validate_agent_handoff(
    from_agent: str, to_agent: str, state: ProjectState
) -> tuple[bool, Optional[str]]:
    """Validate if a handoff is appropriate given current state.

    Args:
        from_agent: Source agent
        to_agent: Target agent
        state: Current project state

    Returns:
        Tuple of (is_valid, error_message)
    """
    # PM can only handoff to manager
    if from_agent == "pm" and to_agent != "manager":
        return False, f"PM can only handoff to manager, not {to_agent}"

    # Manager can handoff to engineer (has PRD) or tester (has code)
    if from_agent == "manager":
        if to_agent == "engineer" and not state.prd:
            return False, "Cannot handoff to engineer: PRD not created"
        if to_agent == "tester" and not state.code_files:
            return False, "Cannot handoff to tester: Code not written"

    # Engineer should handoff to manager after architecture or code
    if from_agent == "engineer" and to_agent == "tester":
        if not state.code_files:
            return False, "Cannot handoff to tester: Code not written yet"

    # Tester should handoff to manager after tests or engineer for fixes
    if from_agent == "tester" and to_agent == "manager":
        if not state.tests:
            return False, "Tester should complete tests before handoff to manager"

    return True, None
