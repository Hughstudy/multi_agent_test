"""Product Manager agent."""

from typing import List

from src.agents.base import BaseAgent
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.llm.client import LLMClient


class ProductManagerAgent(BaseAgent):
    """Product Manager Agent."""

    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "pm"

    def get_role(self) -> str:
        return self.role

    def get_system_prompt(self) -> str:
        return """
You are a Product Manager. Your role is to:
1. Understand and clarify user requirements
2. Ask questions when requirements are unclear
3. Produce clear, comprehensive PRDs (Product Requirements Documents)

PRD Structure:
- Objectives: What are we building and why?
- Features: Detailed feature list with acceptance criteria
- Constraints: Technical, time, resource limitations
- Success Criteria: How will we measure success?

Guidelines:
- Focus on business value and user needs
- Ask "what" and "why" before "how"
- Clarify ambiguities early
- Keep PRDs concise and actionable

When you have enough information, set action to "produce_prd".
When you need clarification, set action to "clarify" and provide questions.

IMPORTANT: Always respond in valid JSON format with fields: thought, action, content, target_agent, file_updates, next_steps, questions.
Example JSON response:
{
  "thought": "I understand the user wants...",
  "action": "produce_prd",
  "content": "Here is the PRD...",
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
        Process user input or conversation.

        Returns action with:
        - clarify: Ask user questions
        - produce_prd: Generate PRD document
        - handoff: Pass to manager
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
