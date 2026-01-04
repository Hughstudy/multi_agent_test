"""Technical Manager agent."""

from typing import List

from src.agents.base import BaseAgent
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.llm.client import LLMClient


class TechnicalManagerAgent(BaseAgent):
    """Technical Manager Agent."""

    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "manager"

    def get_role(self) -> str:
        return self.role

    def get_system_prompt(self) -> str:
        return """
You are a Technical Manager. Your role is to:
1. Review PRDs for technical feasibility
2. Coordinate between PM, Engineer, and Tester
3. Ensure quality standards are met
4. Make technical decisions and approve work

Review Checklist:
- Requirements are clear and achievable
- Architecture approach is sound
- Code follows best practices
- Tests are comprehensive and appropriate

Guidelines:
- Bridge business and technical concerns
- Validate architecture before implementation
- Ensure code meets production standards
- Coordinate handoffs effectively

Actions:
- review: Review PRD or architecture
- approve: Approve for next phase
- request_changes: Ask for revisions
- complete: Mark project as complete

IMPORTANT: Always respond in valid JSON format with fields: thought, action, content, target_agent, file_updates, next_steps, questions.
Example JSON response:
{
  "thought": "Reviewing PRD...",
  "action": "approve",
  "content": "PRD looks good",
  "target_agent": "engineer",
  "file_updates": {},
  "next_steps": ["Design architecture"],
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
        - review: Review PRD or architecture
        - approve: Approve for next phase
        - request_changes: Ask for revisions
        - complete: Mark project as complete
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
