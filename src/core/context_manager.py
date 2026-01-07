"""Context management for agent conversations."""

from typing import List
from src.core.state import AgentMessage, AgentContext, ProjectState
from src.config import get_settings


class ContextManager:
    """Manages context compression for agents."""

    def __init__(self) -> None:
        """Initialize context manager."""
        settings = get_settings()
        self.context_limit = settings.context_limit

    def build_agent_context(
        self,
        state: ProjectState,
        agent_role: str,
        recent_history: List[AgentMessage],
        task: str,
    ) -> AgentContext:
        """
        Build compact context for agent.

        Args:
            state: Current project state
            agent_role: Role of the agent
            recent_history: Recent conversation messages
            task: Current task description

        Returns:
            AgentContext with compact information
        """
        system_prompt = self._get_system_prompt(agent_role)
        relevant_state = self._extract_relevant_state(state, agent_role)

        return AgentContext(
            role=agent_role,
            system_prompt=system_prompt,
            relevant_state=relevant_state,
            recent_messages=recent_history[-3:],  # Keep last 3 messages
            current_task=task,
            context_limit=self.context_limit,
        )

    def _get_system_prompt(self, role: str) -> str:
        """Get system prompt for agent role."""
        prompts = {
            "pm": """You are a Product Manager. Focus on understanding requirements and creating clear PRDs.""",
            "manager": """You are a Technical Manager. Coordinate technical work and ensure quality.""",
            "engineer": """You are a Software Engineer. Design architecture and write production Python code.""",
            "tester": """You are a QA Tester. Review code and generate comprehensive pytest tests.""",
        }
        return prompts.get(role, "You are an AI assistant.")

    def _extract_relevant_state(self, state: ProjectState, agent_role: str) -> dict:
        """Extract state relevant to agent role."""
        if agent_role == "pm":
            return {"requirement": state.requirement, "prd": state.prd}
        elif agent_role == "manager":
            return {
                "requirement": state.requirement,
                "prd": state.prd,
                "architecture": state.architecture,
                "active_phase": state.active_phase,
            }
        elif agent_role == "engineer":
            return {
                "prd": state.prd,
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
            }
        elif agent_role == "tester":
            return {
                "architecture": state.architecture,
                "code_files": list(state.code_files.keys()),
                "tests": list(state.tests.keys()),
            }
        return {}

    def summarize_history(self, history: List[AgentMessage]) -> str:
        """Summarize older conversation history."""
        if len(history) <= 3:
            return ""

        older_messages = history[:-3]
        agent_messages = [msg for msg in older_messages if msg.agent != "user"]
        if not agent_messages:
            return "No previous context available."

        return f"Previous conversation involved {len(agent_messages)} agent exchanges."

    def extract_relevant_state(self, state: ProjectState, agent_role: str) -> dict:
        """
        Extract state relevant to agent role.

        Args:
            state: Current project state
            agent_role: Role of the agent

        Returns:
            Dictionary with relevant state
        """
        return self._extract_relevant_state(state, agent_role)

    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.

        Args:
            text: Text to estimate tokens for

        Returns:
            Estimated token count (approximately 4 chars per token)
        """
        return len(text) // 4
