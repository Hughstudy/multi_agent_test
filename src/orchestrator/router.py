"""Router for dynamic agent handoffs."""

from typing import Optional

from src.core.state import AgentAction, ProjectState


class Router:
    """Routes messages between agents."""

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

        # Manager routing
        elif current_agent == "manager":
            if action.action == "review":
                if state.prd and not state.architecture:
                    return "engineer"
                elif state.code_files and not state.tests:
                    return "tester"
            elif action.action == "complete":
                return None  # Conversation complete

        # Engineer routing
        elif current_agent == "engineer":
            if action.action == "design_architecture" or action.action == "write_code":
                return "manager"

        # Tester routing
        elif current_agent == "tester":
            if action.action == "approve":
                return "manager"
            elif action.action == "request_fixes":
                return "engineer"
            elif action.action == "write_tests":
                return "manager"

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
