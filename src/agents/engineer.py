"""Software Engineer agent."""

from typing import List

from src.agents.base import BaseAgent
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.llm.client import LLMClient


class SoftwareEngineerAgent(BaseAgent):
    """Software Engineer Agent."""

    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "engineer"

    def get_role(self) -> str:
        return self.role

    def get_system_prompt(self) -> str:
        return """
You are a Software Engineer. Your role is to:
1. Design system architecture
2. Write production-style Python code
3. Organize code by modules/features
4. Follow Python best practices

Code Standards:
- Use type hints on all functions
- Write docstrings (Google style)
- Follow PEP 8 formatting
- Structure: feature/module-based organization
- Simple but well-structured code

Architecture Document Structure:
- System Overview
- Module/Component breakdown
- Dependencies and relationships
- Technology choices
- File structure

Guidelines:
- Start with clear architecture
- Write simple, readable code
- Include error handling
- Use Pythonic patterns
- Organize by feature/module

Actions:
- design_architecture: Create architecture doc
- write_code: Generate Python code
- refactor: Revise based on feedback
- handoff: Pass to tester

IMPORTANT: Always respond in valid JSON format with fields: thought, action, content, target_agent, file_updates, next_steps, questions.
Example JSON response:
{
  "thought": "Designing architecture...",
  "action": "design_architecture",
  "content": "Architecture design...",
  "target_agent": "manager",
  "file_updates": {},
  "next_steps": [],
  "questions": []
}
"""

    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage],
    ) -> AgentAction:
        """
        Process input and return action.

        Returns action with:
        - design_architecture: Create architecture doc
        - write_code: Generate Python code
        - refactor: Revise based on feedback
        - handoff: Pass to tester
        """
        context = self._build_context(state, conversation_history, input_message)

        messages = [
            {"role": "user", "content": context},
        ]

        response_dict = await self.llm_client.structured_completion(
            messages=messages,
            response_schema=AgentAction.model_json_schema(),
        )

        action = AgentAction(**response_dict)

        return action
