"""Flow manager for conversation phases."""

import logging
from typing import List, Optional

from src.core.state import AgentAction, ProjectState, AgentMessage

logger = logging.getLogger(__name__)


class FlowManager:
    """Manages conversation flow and phases.

    The FlowManager tracks the development phase and ensures smooth
    transitions between phases based on agent actions.
    """

    # Phase definitions
    PHASE_REQUIREMENTS = "requirements"
    PHASE_ARCHITECTURE = "architecture"
    PHASE_IMPLEMENTATION = "implementation"
    PHASE_TESTING = "testing"
    PHASE_COMPLETE = "complete"
    PHASE_WAITING_USER = "waiting_user"

    ALL_PHASES = {
        PHASE_REQUIREMENTS,
        PHASE_ARCHITECTURE,
        PHASE_IMPLEMENTATION,
        PHASE_TESTING,
        PHASE_COMPLETE,
        PHASE_WAITING_USER,
    }

    # Phase transition rules: current_phase -> {action: next_phase}
    TRANSITIONS = {
        PHASE_REQUIREMENTS: {
            "produce_prd": PHASE_ARCHITECTURE,
            "clarify": PHASE_WAITING_USER,
        },
        PHASE_ARCHITECTURE: {
            "design_architecture": PHASE_IMPLEMENTATION,
        },
        PHASE_IMPLEMENTATION: {
            "write_code": PHASE_TESTING,
        },
        PHASE_TESTING: {
            "write_tests": PHASE_COMPLETE,
            "complete": PHASE_COMPLETE,
        },
        PHASE_WAITING_USER: {
            "produce_prd": PHASE_ARCHITECTURE,
        },
    }

    def update_phase(self, state: ProjectState, action: AgentAction) -> str:
        """
        Update active phase based on action.

        Uses transition rules to determine the next phase. If no rule
        matches, stays in current phase.

        Args:
            state: Current project state
            action: Action taken

        Returns:
            str: New phase name
        """
        current_phase = state.active_phase
        action_type = action.action

        # Get transition rule for current phase
        phase_transitions = self.TRANSITIONS.get(current_phase, {})

        # Apply transition if rule exists
        if action_type in phase_transitions:
            new_phase = phase_transitions[action_type]
            logger.debug(
                f"Phase transition: {current_phase} -> {new_phase} (action: {action_type})"
            )
            return new_phase

        # Handle review action - stay in current phase
        if action_type == "review":
            return current_phase

        # Handle approve action - check state to determine next phase
        if action_type == "approve":
            return self._infer_next_phase_from_state(state)

        # Handle complete action
        if action_type == "complete":
            return self.PHASE_COMPLETE

        # Default: stay in current phase
        logger.debug(f"No phase transition for action {action_type} in phase {current_phase}")
        return current_phase

    def _infer_next_phase_from_state(self, state: ProjectState) -> str:
        """
        Infer next phase based on current state artifacts.

        Args:
            state: Current project state

        Returns:
            Inferred phase name
        """
        if state.is_complete:
            return self.PHASE_COMPLETE
        if state.tests:
            return self.PHASE_COMPLETE
        if state.code_files:
            return self.PHASE_TESTING
        if state.architecture:
            return self.PHASE_IMPLEMENTATION
        if state.prd:
            return self.PHASE_ARCHITECTURE
        return self.PHASE_REQUIREMENTS

    def should_compress_context(
        self,
        conversation: List[AgentMessage],
        threshold: int = 5,
    ) -> bool:
        """
        Determine if context needs compression.

        Args:
            conversation: Current conversation history
            threshold: Message count threshold (default: 5)

        Returns:
            bool: True if should compress, False otherwise
        """
        # Compress if more than threshold messages
        return len(conversation) > threshold

    def compress_context(
        self,
        conversation: List[AgentMessage],
        limit: int = 5,
    ) -> List[AgentMessage]:
        """
        Compress conversation context by keeping recent messages.

        Args:
            conversation: Current conversation history
            limit: Maximum messages to keep

        Returns:
            List[AgentMessage]: Compressed conversation
        """
        if len(conversation) <= limit:
            return conversation

        # Keep recent messages only
        recent = conversation[-limit:]
        logger.debug(f"Compressed context from {len(conversation)} to {len(recent)} messages")
        return recent

    def get_phase_progress(self, state: ProjectState) -> float:
        """
        Calculate progress through phases.

        Args:
            state: Current project state

        Returns:
            Progress as float between 0.0 and 1.0
        """
        phase_order = [
            self.PHASE_REQUIREMENTS,
            self.PHASE_ARCHITECTURE,
            self.PHASE_IMPLEMENTATION,
            self.PHASE_TESTING,
            self.PHASE_COMPLETE,
        ]

        try:
            current_index = phase_order.index(state.active_phase)
            return current_index / (len(phase_order) - 1)
        except ValueError:
            # Unknown phase (e.g., waiting_user)
            return 0.0

    def get_next_expected_phase(self, state: ProjectState) -> Optional[str]:
        """
        Get the next expected phase in the workflow.

        Args:
            state: Current project state

        Returns:
            Next phase name or None if complete
        """
        if state.active_phase == self.PHASE_COMPLETE:
            return None

        # Use artifact presence to determine next expected phase
        return self._infer_next_phase_from_state(state)
