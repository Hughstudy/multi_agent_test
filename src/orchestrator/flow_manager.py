"""Flow manager for conversation phases."""

from typing import List

from src.core.state import AgentAction, ProjectState, AgentMessage


class FlowManager:
    """Manages conversation flow and phases."""

    def update_phase(self, state: ProjectState, action: AgentAction) -> str:
        """
        Update active phase based on action.

        Args:
            state: Current project state
            action: Action taken

        Returns:
            str: New phase name
        """
        current_phase = state.active_phase

        # Phase transitions based on action
        if action.action == "produce_prd":
            return "architecture"
        elif action.action == "design_architecture":
            return "implementation"
        elif action.action == "write_code":
            return "testing"
        elif action.action == "write_tests" or action.action == "complete":
            return "complete"
        elif action.action == "clarify":
            return "waiting_user"

        return current_phase

    def should_compress_context(
        self,
        conversation: List[AgentMessage],
    ) -> bool:
        """Determine if context needs compression.

        Args:
            conversation: Current conversation history

        Returns:
            bool: True if should compress, False otherwise
        """
        # Compress if more than 5 messages in history
        return len(conversation) > 5

    def compress_context(
        self,
        conversation: List[AgentMessage],
        limit: int = 5,
    ) -> List[AgentMessage]:
        """
        Compress conversation context.

        Args:
            conversation: Current conversation history
            limit: Maximum messages to keep

        Returns:
            List[AgentMessage]: Compressed conversation
        """
        if len(conversation) <= limit:
            return conversation

        # Keep recent messages and summarize older ones
        recent = conversation[-limit:]
        return recent
