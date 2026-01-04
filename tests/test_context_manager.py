"""Context manager tests."""

import pytest
from src.core.context_manager import ContextManager
from src.core.state import AgentMessage, ProjectState


@pytest.fixture
def context_manager():
    """Create context manager instance."""
    return ContextManager()


def test_get_system_prompt(context_manager):
    """Test getting system prompts for different roles."""
    pm_prompt = context_manager._get_system_prompt("pm")
    assert "Product Manager" in pm_prompt

    manager_prompt = context_manager._get_system_prompt("manager")
    assert "Technical Manager" in manager_prompt

    engineer_prompt = context_manager._get_system_prompt("engineer")
    assert "Software Engineer" in engineer_prompt

    tester_prompt = context_manager._get_system_prompt("tester")
    assert "QA Tester" in tester_prompt

    unknown_prompt = context_manager._get_system_prompt("unknown")
    assert "AI assistant" in unknown_prompt


def test_extract_relevant_state_pm(context_manager):
    """Test extracting relevant state for PM."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="PRD content",
    )
    relevant = context_manager.extract_relevant_state(state, "pm")

    assert "requirement" in relevant
    assert "prd" in relevant
    assert "architecture" not in relevant


def test_extract_relevant_state_engineer(context_manager):
    """Test extracting relevant state for Engineer."""
    state = ProjectState(
        session_id="test",
        prd="PRD",
        architecture="Architecture",
        code_files={"main.py": "code"},
    )
    relevant = context_manager.extract_relevant_state(state, "engineer")

    assert "prd" in relevant
    assert "architecture" in relevant
    assert "code_files" in relevant
    assert "tests" not in relevant


def test_build_agent_context(context_manager):
    """Test building agent context."""
    state = ProjectState(
        session_id="test",
        requirement="Build API",
        prd="PRD",
        architecture="Architecture",
    )
    history = [
        AgentMessage(agent="user", role="user", content="Build an API"),
        AgentMessage(agent="pm", role="assistant", content="Understood"),
        AgentMessage(agent="pm", role="assistant", content="PRD ready"),
    ]

    context = context_manager.build_agent_context(
        state=state,
        agent_role="manager",
        recent_history=history,
        task="Review PRD",
    )

    assert context.role == "manager"
    assert "Technical Manager" in context.system_prompt
    assert context.recent_messages
    assert context.current_task == "Review PRD"
    assert context.context_limit > 0


def test_build_agent_context_truncates_history(context_manager):
    """Test that context keeps only recent messages."""
    state = ProjectState(session_id="test")
    history = [
        AgentMessage(agent="pm", role="assistant", content=f"Message {i}") for i in range(10)
    ]

    context = context_manager.build_agent_context(
        state=state,
        agent_role="pm",
        recent_history=history,
        task="Test",
    )

    assert len(context.recent_messages) == 3


def test_summarize_history(context_manager):
    """Test summarizing conversation history."""
    history = [
        AgentMessage(agent="pm", role="assistant", content="Understanding..."),
        AgentMessage(agent="engineer", role="assistant", content="Designing..."),
        AgentMessage(agent="tester", role="assistant", content="Testing..."),
        AgentMessage(agent="pm", role="assistant", content="More messages..."),
        AgentMessage(agent="engineer", role="assistant", content="Even more..."),
        AgentMessage(agent="user", role="user", content="Latest message"),
        AgentMessage(agent="pm", role="assistant", content="Another message"),
    ]

    summary = context_manager.summarize_history(history)
    # Should summarize the first 4 messages (7 total - 3 recent = 4 older)
    # Among those, user messages are filtered out, leaving agent messages
    assert "agent exchanges" in summary  # Just verify it mentions exchanges


def test_summarize_history_short(context_manager):
    """Test summarizing short history."""
    history = [
        AgentMessage(agent="user", role="user", content="Hello"),
        AgentMessage(agent="pm", role="assistant", content="Hi"),
    ]

    summary = context_manager.summarize_history(history)
    assert summary == ""


def test_estimate_tokens(context_manager):
    """Test token estimation."""
    text = "This is a test message"
    tokens = context_manager.estimate_tokens(text)

    assert tokens > 0
    assert tokens == len(text) // 4


def test_estimate_tokens_empty(context_manager):
    """Test token estimation with empty text."""
    tokens = context_manager.estimate_tokens("")
    assert tokens == 0
