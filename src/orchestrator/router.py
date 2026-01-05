"""Router for dynamic agent handoffs."""

from typing import Optional, List
from collections import Counter

from src.core.state import AgentAction, AgentMessage, ProjectState
from src.core.exceptions import RoutingError
from src.agents.registry import (
    get_valid_handoff_targets,
    validate_handoff,
    can_agent_perform_action,
)


class Router:
    """Routes messages between agents.

    Routing rules:
    - PM → User (clarify), Manager (produce_prd)
    - Manager → Engineer (approve after PRD), Tester (approve after code),
                PM/Engineer/Tester (handoff), None (complete)
    - Engineer → Manager (design_architecture, write_code), Tester (handoff)
    - Tester → Manager (write_tests, approve), Engineer (request_fixes, handoff)
    - User → PM (always)

    Handoffs are validated against the agent registry to ensure only valid
    transitions are allowed.
    """

    def validate_agent_action(self, agent: str, action: AgentAction) -> None:
        """Validate that an agent can perform the specified action.

        Args:
            agent: Agent role
            action: Action to validate

        Raises:
            RoutingError: If agent cannot perform the action
        """
        if not can_agent_perform_action(agent, action.action):
            raise RoutingError(
                f"Agent {agent} cannot perform action {action.action}",
                current_agent=agent,
            )

        # Validate handoff has valid target
        if action.action == "handoff":
            if not action.target_agent:
                raise RoutingError(
                    "Handoff action requires target_agent",
                    current_agent=agent,
                )
            if not validate_handoff(agent, action.target_agent):
                valid_targets = get_valid_handoff_targets(agent)
                raise RoutingError(
                    f"Invalid handoff from {agent} to {action.target_agent}. "
                    f"Valid targets: {valid_targets}",
                    current_agent=agent,
                )

    def determine_next_agent(
        self,
        current_agent: str,
        action: AgentAction,
        state: ProjectState,
    ) -> Optional[str]:
        """
        Determine next agent based on current state and action.

        Args:
            current_agent: Current agent role
            action: Action taken by current agent
            state: Current project state

        Returns:
            Next agent role or None (conversation complete)
        """
        # PM routing
        if current_agent == "pm":
            if action.action == "clarify":
                return "user"
            elif action.action == "produce_prd":
                return "manager"
            elif action.action == "handoff":
                return action.target_agent or "manager"

        # Manager routing
        elif current_agent == "manager":
            if action.action == "approve":
                # After PRD approval, go to Engineer for architecture
                if state.prd and not state.architecture:
                    return "engineer"
                # After architecture approval, go to Engineer for code
                elif state.architecture and not state.code_files:
                    return "engineer"
                # After code approval, go to Tester
                elif state.code_files and not state.tests:
                    return "tester"
                # After tests approved, project is complete
                elif state.tests:
                    return None
            elif action.action == "review":
                # Review action should determine next step based on state
                if state.prd and not state.architecture:
                    return "engineer"
                elif state.code_files and not state.tests:
                    return "tester"
            elif action.action == "complete":
                return None
            elif action.action == "handoff":
                return action.target_agent

        # Engineer routing
        elif current_agent == "engineer":
            if action.action in ("design_architecture", "write_code"):
                return "manager"
            elif action.action == "handoff":
                return action.target_agent or "manager"

        # Tester routing
        elif current_agent == "tester":
            if action.action in ("write_tests", "approve"):
                return "manager"
            elif action.action == "request_fixes":
                return "engineer"
            elif action.action == "handoff":
                return action.target_agent or "manager"

        # User input always goes to PM
        elif current_agent == "user":
            return "pm"

        return None

    def should_continue(self, state: ProjectState) -> bool:
        """
        Determine if conversation should continue.

        Args:
            state: Current project state

        Returns:
            bool: True if should continue, False if complete
        """
        # Complete if we have all artifacts
        if (
            state.prd
            and state.architecture
            and state.code_files
            and state.tests
            and state.active_phase == "complete"
        ):
            return False

        # Continue if waiting for user input
        if state.needs_clarification:
            return True

        # Continue if not in complete phase
        if state.active_phase != "complete":
            return True

        return False

    def detect_ping_pong(
        self,
        conversation_history: List[AgentMessage],
        window_size: int = 6,
    ) -> Optional[tuple[str, str]]:
        """Detect ping-pong pattern (A→B→A→B...) in recent conversation.

        Args:
            conversation_history: Full conversation history
            window_size: Number of recent messages to analyze (default: 6)

        Returns:
            Tuple of (agent1, agent2) if ping-pong detected, None otherwise
        """
        if len(conversation_history) < 4:
            return None

        # Look at recent messages
        recent = conversation_history[-window_size:]
        agents = [msg.agent for msg in recent if msg.agent != "user"]

        if len(agents) < 4:
            return None

        # Check for alternating pattern
        for i in range(len(agents) - 3):
            if (
                agents[i] == agents[i + 2]
                and agents[i + 1] == agents[i + 3]
                and agents[i] != agents[i + 1]
            ):
                return (agents[i], agents[i + 1])

        return None

    def detect_blocked_progress(
        self,
        conversation_history: List[AgentMessage],
        min_messages: int = 8,
    ) -> bool:
        """Detect if conversation is stuck without progress.

        Signs of blocked progress:
        - Many messages but no artifact creation
        - Same agents repeating similar actions
        - High frequency of clarify/handoff actions

        Args:
            conversation_history: Full conversation history
            min_messages: Minimum messages before considering blocked

        Returns:
            True if progress appears blocked
        """
        if len(conversation_history) < min_messages:
            return False

        # Check for excessive clarifications or handoffs
        recent = conversation_history[-min_messages:]
        actions = []
        for msg in recent:
            if msg.metadata and "action" in msg.metadata:
                actions.append(msg.metadata["action"])

        if not actions:
            return False

        # Count action types
        action_counts = Counter(actions)
        clarify_count = action_counts.get("clarify", 0)
        handoff_count = action_counts.get("handoff", 0)

        # If more than 40% are clarify/handoff, might be blocked
        total_actions = len(actions)
        blocking_actions = clarify_count + handoff_count
        if total_actions > 0 and (blocking_actions / total_actions) > 0.4:
            return True

        return False

    def determine_next_agent_with_context(
        self,
        current_agent: str,
        action: AgentAction,
        state: ProjectState,
        conversation_history: Optional[List[AgentMessage]] = None,
    ) -> Optional[str]:
        """Enhanced routing with pattern detection and context awareness.

        This method improves upon determine_next_agent by considering:
        - Ping-pong patterns (prevents A→B→A→B loops)
        - Blocked progress detection
        - Conversation history patterns

        Args:
            current_agent: Current agent role
            action: Action taken by current agent
            state: Current project state
            conversation_history: Optional conversation history for pattern detection

        Returns:
            Next agent role or None (conversation complete)
        """
        # First, get standard routing decision
        next_agent = self.determine_next_agent(current_agent, action, state)

        # If no conversation history provided, return standard routing
        if not conversation_history:
            return next_agent

        # Detect ping-pong pattern
        ping_pong = self.detect_ping_pong(conversation_history)
        if ping_pong and next_agent in ping_pong:
            # Avoid continuing ping-pong, escalate to manager
            if "manager" not in ping_pong:
                return "manager"

        # Detect blocked progress
        if self.detect_blocked_progress(conversation_history):
            # If progress is blocked and we're not going to manager, escalate
            if next_agent != "manager" and current_agent != "manager":
                return "manager"

        return next_agent
