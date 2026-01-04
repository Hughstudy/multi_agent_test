"""Base agent tests."""

import pytest
from unittest.mock import AsyncMock, patch

from src.agents.base import BaseAgent
from src.core.state import ProjectState, AgentMessage


class MockAgent(BaseAgent):
    """Mock agent for testing."""

    def get_role(self) -> str:
        return "test_agent"

    def get_system_prompt(self) -> str:
        return "You are a test agent."

    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: list,
    ):
        from src.core.state import AgentAction

        return AgentAction(
            thought="Test processing",
            action="complete",
            content="Processed",
        )


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        yield AsyncMock()


@pytest.fixture
def mock_agent(mock_llm_client):
    """Create mock agent."""
    return MockAgent(mock_llm_client)


def test_get_role(mock_agent):
    """Test getting agent role."""
    assert mock_agent.get_role() == "test_agent"


def test_get_system_prompt(mock_agent):
    """Test getting system prompt."""
    prompt = mock_agent.get_system_prompt()
    assert "test agent" in prompt


def test_context_limit_default(mock_agent):
    """Test default context limit."""
    assert mock_agent.context_limit == 2000


def test_extract_relevant_state_pm(mock_agent):
    """Test extracting relevant state for PM."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="PRD content",
    )
    relevant = mock_agent._extract_relevant_state(state)

    # Mock agent returns empty dict (not a recognized role)
    assert isinstance(relevant, dict)


@pytest.mark.asyncio
async def test_process_abstract(mock_agent):
    """Test that process method is async."""
    state = ProjectState(session_id="test")
    result = await mock_agent.process("Test", state, [])

    assert result.action == "complete"
    assert result.content == "Processed"
