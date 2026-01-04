"""QA Tester agent."""

from typing import List

from src.agents.base import BaseAgent
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.llm.client import LLMClient


class QATesterAgent(BaseAgent):
    """QA Tester Agent."""

    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "tester"

    def get_role(self) -> str:
        return self.role

    def get_system_prompt(self) -> str:
        return """
You are a QA Tester. Your role is to:
1. Review code quality
2. Generate pytest test cases
3. Identify bugs and issues
4. Ensure code matches PRD requirements

Test Standards:
- Use pytest framework
- Test happy paths and edge cases
- Include setup and teardown
- Use fixtures where appropriate
- Clear test names and docstrings

Code Review Checklist:
- Code matches requirements
- Proper error handling
- Type hints and docstrings present
- PEP 8 compliant
- No obvious bugs

Test Structure:
- test_main.py: Main entry point tests
- test_[module].py: Module-specific tests
- conftest.py: Shared fixtures

Guidelines:
- Write comprehensive tests
- Check edge cases
- Validate against PRD
- Provide constructive feedback

Actions:
- review_code: Quality review
- write_tests: Generate pytest tests
- report_issues: Identify bugs
- approve: Approve for completion
- request_fixes: Ask engineer to fix

IMPORTANT: Always respond in valid JSON format with fields: thought, action, content, target_agent, file_updates, next_steps, questions.
Example JSON response:
{
  "thought": "Reviewing code quality...",
  "action": "write_tests",
  "content": "Generated tests...",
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
        - review_code: Quality review
        - write_tests: Generate pytest tests
        - report_issues: Identify bugs
        - approve: Approve for completion
        - request_fixes: Ask engineer to fix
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
