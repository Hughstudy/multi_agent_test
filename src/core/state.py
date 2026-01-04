"""Data models for application state."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class AgentMessage(BaseModel):
    """Message in agent conversation."""

    agent: str = Field(description="Agent role or 'user'")
    role: Literal["user", "assistant"] = Field(description="Message role")
    content: str = Field(description="Message content")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Message timestamp"
    )
    metadata: Dict[str, str] = Field(default_factory=dict, description="Additional metadata")


class AgentAction(BaseModel):
    """Action taken by an agent."""

    thought: str = Field(description="Brief reasoning for action")
    action: Literal[
        "produce_prd",
        "ask_question",
        "handoff",
        "complete",
        "design_architecture",
        "write_code",
        "review_code",
        "write_tests",
        "report_issues",
        "approve",
        "request_fixes",
        "clarify",
        "review",
    ] = Field(description="Type of action")
    target_agent: Optional[Literal["pm", "manager", "engineer", "tester", "user"]] = Field(
        default=None, description="Target agent for handoff"
    )
    content: str = Field(description="Main output/response")
    file_updates: Dict[str, str] = Field(default_factory=dict, description="Files to create/update")
    next_steps: List[str] = Field(default_factory=list, description="Suggested next actions")
    questions: List[str] = Field(default_factory=list, description="Questions for user/agents")


class ProjectState(BaseModel):
    """Complete project state."""

    session_id: str = Field(description="Unique session identifier")
    requirement: Optional[str] = Field(default=None, description="User's initial requirement")
    prd: Optional[str] = Field(default=None, description="Product Requirements Document")
    architecture: Optional[str] = Field(default=None, description="System architecture document")
    code_files: Dict[str, str] = Field(
        default_factory=dict, description="Generated Python code files"
    )
    tests: Dict[str, str] = Field(default_factory=dict, description="Generated pytest test files")
    conversation: List[AgentMessage] = Field(
        default_factory=list, description="Conversation history"
    )
    active_phase: Literal[
        "requirements", "architecture", "implementation", "testing", "complete", "waiting_user"
    ] = Field(default="requirements", description="Current phase of development")
    needs_clarification: bool = Field(
        default=False, description="Whether clarification is needed from user"
    )
    last_updated: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Last state update time"
    )


class SessionRequest(BaseModel):
    """Request to start a new session."""

    requirement: str = Field(description="User's initial requirement", min_length=1)


class WebSocketMessage(BaseModel):
    """Message sent over WebSocket."""

    type: Literal[
        "message",
        "agent_action",
        "state_update",
        "file_update",
        "error",
        "complete",
    ] = Field(description="Message type")
    data: dict = Field(description="Message data")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Message timestamp"
    )


class AgentContext(BaseModel):
    """Compact context for an agent."""

    role: str = Field(description="Agent role")
    system_prompt: str = Field(description="Agent's system prompt")
    relevant_state: dict = Field(description="Relevant project state")
    recent_messages: List[AgentMessage] = Field(description="Recent conversation messages")
    current_task: str = Field(description="Current task description")
    context_limit: int = Field(default=2000, description="Token limit")


class StateManager:
    """Manages project state storage."""

    def __init__(self):
        """Initialize state manager."""
        self.states: Dict[str, ProjectState] = {}

    def create_state(self, session_id: str, requirement: str) -> ProjectState:
        """
        Create new state for session.

        Args:
            session_id: Unique session identifier
            requirement: User's initial requirement

        Returns:
            ProjectState: Newly created state
        """
        state = ProjectState(session_id=session_id, requirement=requirement)
        self.states[session_id] = state
        return state

    def get_state(self, session_id: str) -> Optional[ProjectState]:
        """
        Get state by session ID.

        Args:
            session_id: Session identifier

        Returns:
            ProjectState if found, None otherwise
        """
        return self.states.get(session_id)

    def update_state(
        self,
        session_id: str,
        updates: dict,
    ) -> ProjectState:
        """
        Update state with partial updates.

        Args:
            session_id: Session identifier
            updates: Dictionary of fields to update

        Returns:
            ProjectState: Updated state

        Raises:
            KeyError: If session_id not found
        """
        if session_id not in self.states:
            raise KeyError(f"Session {session_id} not found")

        state = self.states[session_id]
        state_dict = state.model_dump()

        # Update fields
        for key, value in updates.items():
            if key in state_dict:
                state_dict[key] = value

        # Update timestamp
        state_dict["last_updated"] = datetime.now(timezone.utc)

        # Create new ProjectState with updates
        updated_state = ProjectState(**state_dict)
        self.states[session_id] = updated_state
        return updated_state

    def add_message(
        self,
        session_id: str,
        message: AgentMessage,
    ) -> None:
        """
        Add message to conversation history.

        Args:
            session_id: Session identifier
            message: AgentMessage to add

        Raises:
            KeyError: If session_id not found
        """
        if session_id not in self.states:
            raise KeyError(f"Session {session_id} not found")

        state = self.states[session_id]
        state.conversation.append(message)
        state.last_updated = datetime.now(timezone.utc)

    def delete_state(self, session_id: str) -> None:
        """
        Delete state for session.

        Args:
            session_id: Session identifier
        """
        if session_id in self.states:
            del self.states[session_id]

    def list_sessions(self) -> List[str]:
        """
        List all active session IDs.

        Returns:
            List of session IDs
        """
        return list(self.states.keys())
