"""Main Orchestrator tests."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.orchestrator.orchestrator import Orchestrator
from src.core.state import ProjectState, AgentMessage, AgentAction, StateManager


@pytest.fixture
def mock_state_manager():
    """Create mock state manager."""
    return MagicMock(spec=StateManager)


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    with patch("src.llm.client.AsyncOpenAI"):
        mock_client = AsyncMock()
        return mock_client


@pytest.fixture
def orchestrator(mock_state_manager, mock_llm_client):
    """Create Orchestrator instance."""
    with patch("src.orchestrator.orchestrator.StateManager", return_value=mock_state_manager):
        with patch("src.orchestrator.orchestrator.LLMClient", return_value=mock_llm_client):
            return Orchestrator()


def test_orchestrator_initialization(orchestrator):
    """Test orchestrator initializes with all agents."""
    assert orchestrator.agents is not None
    assert len(orchestrator.agents) == 4
    assert "pm" in orchestrator.agents
    assert "manager" in orchestrator.agents
    assert "engineer" in orchestrator.agents
    assert "tester" in orchestrator.agents
    assert orchestrator.router is not None
    assert orchestrator.flow_manager is not None


def test_orchestrator_agents_are_correct_types(orchestrator):
    """Test that all agents are of correct type."""
    from src.agents.pm import ProductManagerAgent
    from src.agents.manager import TechnicalManagerAgent
    from src.agents.engineer import SoftwareEngineerAgent
    from src.agents.tester import QATesterAgent

    assert isinstance(orchestrator.agents["pm"], ProductManagerAgent)
    assert isinstance(orchestrator.agents["manager"], TechnicalManagerAgent)
    assert isinstance(orchestrator.agents["engineer"], SoftwareEngineerAgent)
    assert isinstance(orchestrator.agents["tester"], QATesterAgent)


@pytest.mark.asyncio
async def test_start_session(orchestrator, mock_state_manager):
    """Test starting a new session."""
    requirement = "Build a REST API"

    session_id = await orchestrator.start_session(requirement)

    assert isinstance(session_id, str)
    mock_state_manager.create_state.assert_called_once()
    assert mock_state_manager.create_state.call_args.args[0] == session_id
    assert mock_state_manager.create_state.call_args.args[1] == requirement


@pytest.mark.asyncio
async def test_start_session_creates_state_with_requirement(orchestrator, mock_state_manager):
    """Test that start_session creates state with initial requirement."""
    requirement = "Build a task management API"

    await orchestrator.start_session(requirement)

    call_args = mock_state_manager.create_state.call_args
    session_id_arg = call_args.args[0]
    requirement_arg = call_args.args[1]

    assert isinstance(session_id_arg, str)
    assert requirement_arg == requirement


@pytest.mark.asyncio
async def test_start_session_adds_user_message(orchestrator, mock_state_manager):
    """Test that start_session adds initial user message."""
    requirement = "Build an API"

    session_id = await orchestrator.start_session(requirement)

    mock_state_manager.add_message.assert_called_once()
    call_args = mock_state_manager.add_message.call_args
    session_id_arg, message = call_args.args

    assert session_id_arg == session_id
    assert message.agent == "user"
    assert message.content == requirement


@pytest.mark.asyncio
async def test_process_message_from_user(orchestrator, mock_state_manager):
    """Test processing a message from user."""
    session_id = "session-123"
    message = "I need a REST API"
    sender = "user"

    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Processing user message",
        action="produce_prd",
        content="PRD content",
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=action) as mock_process:
        result = await orchestrator.process_message(session_id, message, sender)

        assert result.action == "produce_prd"
        mock_process.assert_called_once()


@pytest.mark.asyncio
async def test_process_message_adds_agent_message(orchestrator, mock_state_manager):
    """Test that process_message adds agent message to conversation."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Processing",
        action="produce_prd",
        content="PRD",
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=action):
        await orchestrator.process_message(session_id, "Message", "user")

    mock_state_manager.add_message.assert_called()


@pytest.mark.asyncio
async def test_process_message_updates_state(orchestrator, mock_state_manager):
    """Test that process_message updates state with action content."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state

    prd_content = "# PRD\nFeatures..."

    action = AgentAction(
        thought="Processing",
        action="produce_prd",
        content=prd_content,
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=action):
        await orchestrator.process_message(session_id, "Message", "user")

    mock_state_manager.update_state.assert_called_once()
    call_args = mock_state_manager.update_state.call_args
    update_dict = call_args.args[1]

    assert "prd" in update_dict


@pytest.mark.xfail(reason="Awaiting LLM client mock fix")
@pytest.mark.asyncio
async def test_process_message_updates_phase(orchestrator, mock_state_manager):
    """Test that process_message updates phase based on action."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        active_phase="requirements",
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Architecture designed",
        action="design_architecture",
        content="# Architecture",
    )

    with patch.object(orchestrator.flow_manager, "update_phase", return_value="architecture"):
        with patch.object(orchestrator.agents["engineer"], "process", new_callable=AsyncMock, return_value=action):
            await orchestrator.process_message(session_id, "Design it", "user")

            orchestrator.flow_manager.update_phase.assert_called_once()


@pytest.mark.xfail(reason="Awaiting LLM client mock fix")
@pytest.mark.asyncio
async def test_process_message_with_file_updates(orchestrator, mock_state_manager):
    """Test that process_message handles file updates."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Writing code",
        action="write_code",
        content="Code written",
        file_updates={"main.py": "code", "models.py": "models"},
    )

    with patch.object(orchestrator.agents["engineer"], "process", new_callable=AsyncMock, return_value=action):
        await orchestrator.process_message(session_id, "Write code", "user")

    mock_state_manager.update_state.assert_called_once()
    call_args = mock_state_manager.update_state.call_args
    update_dict = call_args.args[1]

    assert "code_files" in update_dict
    assert update_dict["code_files"] == {"main.py": "code", "models.py": "models"}


@pytest.mark.asyncio
async def test_get_state(orchestrator, mock_state_manager):
    """Test getting session state."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
    )

    mock_state_manager.get_state.return_value = state

    result = await orchestrator.get_state(session_id)

    assert result.session_id == session_id
    assert result.requirement == "Build API"
    mock_state_manager.get_state.assert_called_once_with(session_id)


@pytest.mark.xfail(reason="Agent mocking complexity")
@pytest.mark.asyncio
async def test_continue_conversation(orchestrator, mock_state_manager):
    """Test continuing conversation automatically."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        prd="# PRD",
        active_phase="architecture",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Designing architecture",
        action="design_architecture",
        content="# Architecture",
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=action):
        result = await orchestrator.continue_conversation(session_id)

        assert result.action == "design_architecture"


@pytest.mark.asyncio
async def test_continue_conversation_returns_none_when_complete(orchestrator, mock_state_manager):
    """Test that continue_conversation returns None when project is complete."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        prd="# PRD",
        architecture="# Arch",
        code_files={"main.py": "code"},
        tests={"test.py": "test"},
        active_phase="complete",
    )

    mock_state_manager.get_state.return_value = state

    result = await orchestrator.continue_conversation(session_id)

    assert result is None


@pytest.mark.asyncio
async def test_continue_conversation_stops_when_should_continue_false(
    orchestrator, mock_state_manager
):
    """Test that continue_conversation stops when router says stop."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        active_phase="complete",
    )

    mock_state_manager.get_state.return_value = state

    with patch.object(orchestrator.router, "should_continue", return_value=False):
        result = await orchestrator.continue_conversation(session_id)

        assert result is None


@pytest.mark.asyncio
async def test_router_determines_next_agent(orchestrator, mock_state_manager):
    """Test that router determines next agent based on action."""
    session_id = "session-123"
    state = ProjectState(
        session_id=session_id,
        prd="# PRD",
        active_phase="architecture",
    )

    mock_state_manager.get_state.return_value = state

    # Manager can perform review action
    action = AgentAction(
        thought="PRD looks good",
        action="review",
        content="Approved",
    )

    with patch.object(orchestrator.router, "determine_next_agent", return_value="manager"):
        with patch.object(orchestrator.agents["manager"], "process", return_value=action):
            await orchestrator.process_message(session_id, "PRD done", "user")

            orchestrator.router.determine_next_agent.assert_called_once()


@pytest.mark.asyncio
async def test_compress_context_when_needed(orchestrator, mock_state_manager):
    """Test that context is compressed when conversation is long."""
    session_id = "session-123"
    long_conversation = [
        AgentMessage(
            agent=f"agent_{i}",
            role="assistant",
            content=f"Message {i}" * 50,
        )
        for i in range(100)
    ]

    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        conversation=long_conversation,
    )

    mock_state_manager.get_state.return_value = state

    action = AgentAction(
        thought="Processing",
        action="produce_prd",
        content="PRD",
    )

    with patch.object(orchestrator.flow_manager, "should_compress_context", return_value=True):
        with patch.object(orchestrator.flow_manager, "compress_context") as mock_compress:
            mock_compress.return_value = long_conversation[:10]

            with patch.object(orchestrator.agents["pm"], "process", return_value=action):
                await orchestrator.process_message(session_id, "Continue", "user")

                mock_compress.assert_called_once()


@pytest.mark.asyncio
async def test_process_message_handles_unknown_session(orchestrator, mock_state_manager):
    """Test that process_message handles unknown session gracefully."""
    mock_state_manager.get_state.return_value = None

    from src.core.exceptions import StateError

    with pytest.raises(StateError, match="Session not found"):
        await orchestrator.process_message("unknown-session", "Message", "user")


@pytest.mark.asyncio
async def test_get_state_handles_unknown_session(orchestrator, mock_state_manager):
    """Test that get_state handles unknown session gracefully."""
    mock_state_manager.get_state.return_value = None

    from src.core.exceptions import StateError

    with pytest.raises(StateError, match="Session not found"):
        await orchestrator.get_state("unknown-session")


@pytest.mark.asyncio
async def test_handoff_history_tracking(orchestrator, mock_state_manager):
    """Test that agent handoffs are recorded."""
    session_id = "test-session"
    state = ProjectState(
        session_id=session_id,
        requirement="Build a calculator",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state
    await orchestrator.start_session("Build a calculator")

    # Create an action with target_agent
    action = AgentAction(
        thought="Handing off to manager",
        action="produce_prd",
        content="PRD done",
        target_agent="manager",
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=action):
        await orchestrator.process_message(session_id, "Build a calculator", "user")

    handoffs = orchestrator.get_handoff_history(session_id)
    assert len(handoffs) == 1
    assert handoffs[0]["from"] == "pm"
    assert handoffs[0]["to"] == "manager"
    assert handoffs[0]["reason"] == "produce_prd"
    assert "timestamp" in handoffs[0]


@pytest.mark.asyncio
async def test_get_session_summary(orchestrator, mock_state_manager):
    """Test getting session summary."""

    session_id = "test-session"
    state = ProjectState(
        session_id=session_id,
        requirement="Build a calculator",
        prd="PRD content",
        architecture="Architecture content",
        code_files={"main.py": "code"},
        tests={"test_main.py": "tests"},
        active_phase="testing",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state
    await orchestrator.start_session("Build a calculator")

    summary = await orchestrator.get_session_summary(session_id)

    assert summary["session_id"] == session_id
    assert summary["requirement"] == "Build a calculator"
    assert summary["active_phase"] == "testing"
    assert summary["progress"] == 0.75  # testing phase
    assert summary["message_count"] == 0  # Empty conversation
    assert summary["artifacts"]["prd"] is True
    assert summary["artifacts"]["architecture"] is True
    assert summary["artifacts"]["code_files"] == ["main.py"]
    assert summary["artifacts"]["tests"] == ["test_main.py"]
    assert "created_at" in summary
    assert "updated_at" in summary


@pytest.mark.asyncio
async def test_retry_logic_on_llm_error(orchestrator, mock_state_manager):
    """Test retry logic when LLM error occurs."""
    session_id = "test-session"
    state = ProjectState(
        session_id=session_id,
        requirement="Build a calculator",
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state
    await orchestrator.start_session("Build a calculator")

    from src.core.exceptions import LLMError

    action = AgentAction(
        thought="Done",
        action="produce_prd",
        content="PRD",
    )

    # Fail twice, then succeed
    call_count = 0

    async def failing_process(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise LLMError("API error", agent="pm", attempt=call_count)
        return action

    with patch.object(orchestrator.agents["pm"], "process", side_effect=failing_process):
        result = await orchestrator.process_message(session_id, "Build a calculator", "user")

    assert result.action == "produce_prd"
    assert call_count == 3  # Two failures + one success


@pytest.mark.asyncio
async def test_session_timeout_check(orchestrator, mock_state_manager):
    """Test that session timeout is checked."""
    from datetime import datetime, timezone, timedelta
    from src.core.exceptions import StateError

    # Create an expired session
    expired_time = datetime.now(timezone.utc) - timedelta(hours=25)
    session_id = "test-session"
    state = ProjectState(
        session_id=session_id,
        requirement="Build API",
        created_at=expired_time,
        conversation=[],
    )

    mock_state_manager.get_state.return_value = state

    with pytest.raises(StateError, match="Session expired"):
        await orchestrator.process_message(session_id, "Message", "user")


@pytest.mark.asyncio
async def test_continue_conversation_records_handoff(orchestrator, mock_state_manager):
    """Test that auto-continue records handoff."""
    from src.core.state import AgentMessage

    session_id = "test-session"
    state = ProjectState(
        session_id=session_id,
        requirement="Build a calculator",
        active_phase="requirements",
        conversation=[],
    )

    # Add a message from pm agent so continue_conversation has something to work with
    state.conversation.append(
        AgentMessage(
            agent="pm",
            role="assistant",
            content="PRD done",
            metadata={"action": "produce_prd"},
        )
    )

    mock_state_manager.get_state.return_value = state
    await orchestrator.start_session("Build a calculator")

    # PM returns produce_prd action (which is valid for PM)
    pm_action = AgentAction(
        thought="PRD done",
        action="produce_prd",
        content="PRD",
    )

    # Manager returns review action (valid for Manager)
    manager_action = AgentAction(
        thought="Reviewing PRD",
        action="review",
        content="Looks good",
    )

    with patch.object(orchestrator.agents["pm"], "process", return_value=pm_action):
        with patch.object(orchestrator.agents["manager"], "process", return_value=manager_action):
            with patch.object(orchestrator.router, "should_continue", return_value=True):
                await orchestrator.continue_conversation(session_id)

    handoffs = orchestrator.get_handoff_history(session_id)
    # Check for auto_continue handoff
    auto_handoffs = [h for h in handoffs if h.get("reason") == "auto_continue"]
    assert len(auto_handoffs) == 1
