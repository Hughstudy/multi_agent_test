"""Base agent interface."""

import json
import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from pydantic import ValidationError

from src.core.state import AgentMessage, AgentAction, ProjectState
from src.core.exceptions import LLMError
from src.llm.client import LLMClient

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Base class for all agents.

    Provides common functionality for agent processing including context building,
    state extraction, and LLM interaction. Subclasses only need to define their
    role and system prompt.
    """

    def __init__(self, llm_client: LLMClient):
        """Initialize base agent.

        Args:
            llm_client: LLM client for API calls
        """
        self.llm_client = llm_client
        self.context_limit = 2000

    @abstractmethod
    def get_role(self) -> str:
        """Return agent role identifier.

        Returns:
            str: Agent role (e.g., "pm", "manager", "engineer", "tester")
        """
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return agent's system prompt.

        Returns:
            str: System prompt for this agent
        """
        pass

    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage],
        collaboration_context: Optional[str] = None,
    ) -> AgentAction:
        """
        Process input and return action.

        This default implementation builds context, calls the LLM, and parses
        the response. Subclasses can override for custom behavior.

        Args:
            input_message: Current message to process
            state: Current project state
            conversation_history: Recent conversation history
            collaboration_context: Optional collaboration context string

        Returns:
            AgentAction with next step
        """
        context = self._build_context(
            state, conversation_history, input_message, collaboration_context
        )

        messages = [{"role": "user", "content": context}]

        try:
            response_dict = await self.llm_client.structured_completion(
                messages=messages,
                response_schema=AgentAction.model_json_schema(),
            )
            action = AgentAction(**response_dict)

            logger.debug(f"Agent {self.get_role()} processed action: {action.action}")
            return action

        except LLMError as e:
            # API/LLM failures - suggest retry
            logger.error(f"Agent {self.get_role()} LLM error: {str(e)}")
            return self._create_retry_action(e, state)

        except ValidationError as e:
            # Invalid response format - ask for clarification
            logger.error(f"Agent {self.get_role()} validation error: {str(e)}")
            return self._create_clarification_action(e, state)

        except Exception as e:
            # Unknown errors - escalate to manager
            logger.error(f"Agent {self.get_role()} unexpected error: {str(e)}")
            return self._create_escalation_action(e, state)

    def _build_context(
        self,
        state: ProjectState,
        conversation_history: List[AgentMessage],
        task: str,
        collaboration_context: Optional[str] = None,
    ) -> str:
        """
        Build compact context string for agent LLM calls.

        Context structure:
        1. System prompt with agent role and guidelines
        2. Current task/message
        3. Relevant state (filtered by agent role)
        4. Recent conversation history (last 3 messages)
        5. Collaboration context (if provided)

        Args:
            state: Current project state
            conversation_history: Recent messages
            task: Current task description
            collaboration_context: Optional collaboration context

        Returns:
            str: Formatted context string for LLM
        """
        context_parts = [
            self._build_system_section(),
            self._build_task_section(task),
            self._build_state_section(state),
            self._build_conversation_section(conversation_history),
            self._build_collaboration_section(collaboration_context),
        ]

        # Filter out empty sections
        return "\n".join(part for part in context_parts if part)

    def _build_system_section(self) -> str:
        """Build system prompt section.

        Returns:
            str: Formatted system section
        """
        system_prompt = self.get_system_prompt()
        return f"<system>\n{system_prompt}\n</system>"

    def _build_task_section(self, task: str) -> str:
        """Build task section.

        Args:
            task: Current task description

        Returns:
            str: Formatted task section
        """
        return f"\n<task>\n{task}\n</task>"

    def _build_state_section(self, state: ProjectState) -> str:
        """Build state section with relevant information.

        Args:
            state: Current project state

        Returns:
            str: Formatted state section or empty string if no relevant state
        """
        relevant = self._extract_relevant_state(state)
        if relevant:
            return f"\n<state>\n{json.dumps(relevant, indent=2)}\n</state>"
        return ""

    def _build_conversation_section(
        self, conversation_history: List[AgentMessage]
    ) -> str:
        """Build conversation history section.

        Args:
            conversation_history: Recent messages

        Returns:
            str: Formatted conversation section or empty string if no history
        """
        if not conversation_history:
            return ""

        # Keep last 3 messages for context window efficiency
        recent = conversation_history[-3:]
        conversation_text = "\n".join(
            [f"{msg.agent}: {msg.content}" for msg in recent]
        )
        return f"\n<conversation>\n{conversation_text}\n</conversation>"

    def _build_collaboration_section(
        self, collaboration_context: Optional[str]
    ) -> str:
        """Build collaboration context section with enhanced formatting.

        The collaboration section provides:
        - Agent contributions (who created what)
        - Handoff chain (workflow history)
        - Artifact ownership and timeline

        Args:
            collaboration_context: Optional collaboration context

        Returns:
            str: Formatted collaboration section or empty string if no context
        """
        if not collaboration_context:
            return ""

        # Enhanced collaboration section with clear header
        return (
            f"\n<collaboration>\n"
            f"## Team Collaboration Context\n\n"
            f"{collaboration_context}\n\n"
            f"**Note:** Build on your teammates' work. Reference their contributions "
            f"when making decisions. Avoid duplicating efforts or reversing decisions "
            f"without clear justification.\n"
            f"</collaboration>"
        )

    def _extract_relevant_state(self, state: ProjectState) -> dict:
        """
        Extract state relevant to this agent's role.

        Each agent type needs different information:
        - PM: Requirements and PRD
        - Manager: Full overview for coordination
        - Engineer: PRD, architecture, existing code
        - Tester: Architecture and code to test

        Args:
            state: Current project state

        Returns:
            dict: Relevant state information
        """
        role = self.get_role()

        if role == "pm":
            return {
                "requirement": state.requirement,
                "prd": state.prd,
                "needs_clarification": state.needs_clarification,
            }
        elif role == "manager":
            return {
                "requirement": state.requirement,
                "prd": state.prd,
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
                "tests": list(state.tests.keys()),
                "active_phase": state.active_phase,
            }
        elif role == "engineer":
            return {
                "prd": state.prd,
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
                "active_phase": state.active_phase,
            }
        elif role == "tester":
            return {
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
                "tests": list(state.tests.keys()),
                "prd": state.prd,  # For validation
            }

        return {}

    def _compress_history(self, history: List[AgentMessage]) -> str:
        """
        Compress conversation history into a summary.

        Args:
            history: Full conversation history

        Returns:
            str: Compressed summary
        """
        if len(history) <= 3:
            return ""

        older_messages = history[:-3]
        agent_messages = [msg for msg in older_messages if msg.agent != "user"]

        if not agent_messages:
            return "No previous context available."

        # Count messages by agent type
        agent_counts = {}
        for msg in agent_messages:
            agent_counts[msg.agent] = agent_counts.get(msg.agent, 0) + 1

        summary_parts = []
        for agent, count in agent_counts.items():
            summary_parts.append(f"{count} {agent} message(s)")

        return "Previous context: " + ", ".join(summary_parts)

    def _create_retry_action(
        self, error: LLMError, state: ProjectState
    ) -> AgentAction:
        """Create action for API/LLM failure with retry suggestion.

        Args:
            error: The LLM error that occurred
            state: Current project state

        Returns:
            AgentAction suggesting retry
        """
        attempt_info = f" (attempt {error.attempt})" if hasattr(error, "attempt") and error.attempt else ""
        return AgentAction(
            thought=f"LLM API error{attempt_info}: {str(error)}",
            action="clarify",
            content=(
                f"I encountered a temporary API issue{attempt_info}. "
                "The service might be experiencing high load. "
                "Please try your request again in a moment."
            ),
        )

    def _create_clarification_action(
        self, error: ValidationError, state: ProjectState
    ) -> AgentAction:
        """Create action for validation errors with clarification request.

        Args:
            error: The validation error that occurred
            state: Current project state

        Returns:
            AgentAction requesting clarification
        """
        return AgentAction(
            thought=f"Response validation failed: {str(error)}",
            action="clarify",
            content=(
                "I had trouble understanding the request format. "
                "Could you please rephrase or provide more specific details? "
                "If you're referencing previous work, please include relevant context."
            ),
        )

    def _create_escalation_action(
        self, error: Exception, state: ProjectState
    ) -> AgentAction:
        """Create action for unknown errors with escalation to manager.

        Args:
            error: The unexpected error that occurred
            state: Current project state

        Returns:
            AgentAction escalating to manager
        """
        error_type = type(error).__name__
        return AgentAction(
            thought=f"Unexpected {error_type}: {str(error)}",
            action="handoff",
            content=(
                f"I encountered an unexpected issue ({error_type}) while processing your request. "
                "Escalating to the technical manager for assistance."
            ),
            target_agent="manager",
        )
