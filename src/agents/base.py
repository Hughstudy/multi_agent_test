"""Base agent interface."""

import json
from abc import ABC, abstractmethod
from typing import List

from src.core.state import AgentMessage, AgentAction, ProjectState
from src.llm.client import LLMClient


class BaseAgent(ABC):
    """Base class for all agents."""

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

    @abstractmethod
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage],
    ) -> AgentAction:
        """
        Process input and return action.

        Args:
            input_message: Current message to process
            state: Current project state
            conversation_history: Recent conversation history

        Returns:
            AgentAction with next step
        """
        pass

    def _build_context(
        self,
        state: ProjectState,
        conversation_history: List[AgentMessage],
        task: str,
    ) -> str:
        """
        Build compact context string for agent LLM calls.

        Args:
            state: Current project state
            conversation_history: Recent messages
            task: Current task description

        Returns:
            str: Formatted context string for LLM
        """
        system_prompt = self.get_system_prompt()

        # Build context sections
        context_parts = [f"<system>\n{system_prompt}\n</system>"]

        # Add task
        context_parts.append(f"\n<task>\n{task}\n</task>")

        # Add relevant state
        relevant = self._extract_relevant_state(state)
        if relevant:
            context_parts.append(f"\n<state>\n{json.dumps(relevant, indent=2)}\n</state>")

        # Add recent conversation
        if conversation_history:
            recent = conversation_history[-3:]  # Keep last 3 messages
            conversation_text = "\n".join([f"{msg.agent}: {msg.content}" for msg in recent])
            context_parts.append(f"\n<conversation>\n{conversation_text}\n</conversation>")

        return "\n".join(context_parts)

    def _extract_relevant_state(self, state: ProjectState) -> dict:
        """
        Extract state relevant to this agent.

        Args:
            state: Current project state

        Returns:
            dict: Relevant state information
        """
        role = self.get_role()
        if role == "pm":
            return {"requirement": state.requirement, "prd": state.prd}
        elif role == "manager":
            return {
                "requirement": state.requirement,
                "prd": state.prd,
                "architecture": state.architecture,
                "active_phase": state.active_phase,
            }
        elif role == "engineer":
            return {
                "prd": state.prd,
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
            }
        elif role == "tester":
            return {
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
                "tests": list(state.tests.keys()),
            }
        return {}

    def _compress_history(self, history: List[AgentMessage]) -> str:
        """
        Compress conversation history.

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

        return f"Previous conversation involved {len(agent_messages)} agent exchanges."
