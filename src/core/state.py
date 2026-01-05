"""Data models for application state."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, Field, field_validator, model_validator


class AgentMessage(BaseModel):
    """Message in agent conversation."""

    agent: str = Field(description="Agent role or 'user'", min_length=1)
    role: Literal["user", "assistant"] = Field(description="Message role")
    content: str = Field(description="Message content", min_length=1)
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Message timestamp"
    )
    metadata: Dict[str, str] = Field(default_factory=dict, description="Additional metadata")

    @field_validator("agent")
    @classmethod
    def validate_agent(cls, v: str) -> str:
        """Validate agent field is not empty.

        Args:
            v: Agent value to validate

        Returns:
            Validated agent string

        Raises:
            ValueError: If agent is empty or only whitespace
        """
        if not v or not v.strip():
            raise ValueError("agent cannot be empty")
        return v.strip()

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        """Validate content is not empty.

        Args:
            v: Content value to validate

        Returns:
            Validated content string

        Raises:
            ValueError: If content is empty or only whitespace
        """
        if not v or not v.strip():
            raise ValueError("content cannot be empty")
        return v


class AgentAction(BaseModel):
    """Action taken by an agent."""

    thought: str = Field(description="Brief reasoning for action", min_length=0)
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
    content: str = Field(default="", description="Main output/response")
    file_updates: Dict[str, str] = Field(default_factory=dict, description="Files to create/update")
    next_steps: List[str] = Field(default_factory=list, description="Suggested next actions")
    questions: List[str] = Field(default_factory=list, description="Questions for user/agents")

    @field_validator("file_updates")
    @classmethod
    def validate_file_updates(cls, v: Dict[str, str]) -> Dict[str, str]:
        """Validate file updates have non-empty paths.

        Args:
            v: File updates dictionary

        Returns:
            Validated file updates

        Raises:
            ValueError: If any file path is empty
        """
        for path in v.keys():
            if not path or not path.strip():
                raise ValueError("file paths cannot be empty")
            # Prevent path traversal
            if ".." in path or path.startswith("/"):
                raise ValueError(f"invalid file path: {path}")
        return v

    @model_validator(mode="after")
    def validate_handoff_has_target(self) -> "AgentAction":
        """Validate that handoff actions have a target agent.

        Returns:
            Validated AgentAction

        Raises:
            ValueError: If handoff action lacks target_agent
        """
        if self.action == "handoff" and not self.target_agent:
            raise ValueError("handoff action requires target_agent")
        return self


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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Session creation time"
    )
    last_updated: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Last state update time"
    )

    # Alias for backwards compatibility
    @property
    def updated_at(self) -> datetime:
        """Alias for last_updated."""
        return self.last_updated

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, v: str) -> str:
        """Validate session ID.

        Args:
            v: Session ID to validate

        Returns:
            Validated session ID

        Raises:
            ValueError: If session ID is empty
        """
        if not v or not v.strip():
            raise ValueError("session_id cannot be empty")
        return v

    @model_validator(mode="after")
    def validate_phase_consistency(self) -> "ProjectState":
        """Validate phase matches state artifacts.

        Returns:
            Validated ProjectState
        """
        # If we have tests, we should be in testing or complete phase
        if self.tests and self.active_phase not in ("testing", "complete"):
            self.active_phase = "complete"

        # If we have code but no tests, we should be in testing phase
        if (
            self.code_files
            and not self.tests
            and self.active_phase not in ("implementation", "testing", "complete")
        ):
            self.active_phase = "testing"

        # If we have architecture but no code, we should be in implementation phase
        if (
            self.architecture
            and not self.code_files
            and self.active_phase not in ("architecture", "implementation", "testing", "complete")
        ):
            self.active_phase = "implementation"

        # If we have PRD but no architecture, we should be in architecture phase
        if (
            self.prd
            and not self.architecture
            and self.active_phase
            not in ("requirements", "architecture", "implementation", "testing", "complete")
        ):
            self.active_phase = "architecture"

        return self

    @property
    def is_complete(self) -> bool:
        """Check if project is complete.

        Returns:
            True if all artifacts are present and phase is complete
        """
        return (
            self.active_phase == "complete"
            and bool(self.prd)
            and bool(self.architecture)
            and bool(self.code_files)
            and bool(self.tests)
        )

    @property
    def file_count(self) -> int:
        """Get total number of generated files.

        Returns:
            Total count of code and test files
        """
        return len(self.code_files) + len(self.tests)


class SessionRequest(BaseModel):
    """Request to start a new session."""

    requirement: str = Field(
        description="User's initial requirement", min_length=1, max_length=10000
    )

    @field_validator("requirement")
    @classmethod
    def validate_requirement(cls, v: str) -> str:
        """Validate requirement is not just whitespace.

        Args:
            v: Requirement to validate

        Returns:
            Validated requirement

        Raises:
            ValueError: If requirement is only whitespace
        """
        if not v.strip():
            raise ValueError("requirement cannot be empty or only whitespace")
        return v.strip()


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
    data: dict = Field(description="Message data", default_factory=dict)
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Message timestamp"
    )

    @field_validator("data")
    @classmethod
    def validate_data_not_empty(cls, v: dict) -> dict:
        """Validate data is not None.

        Args:
            v: Data to validate

        Returns:
            Validated data
        """
        if v is None:
            return {}
        return v


class AgentContext(BaseModel):
    """Compact context for an agent."""

    role: str = Field(description="Agent role")
    system_prompt: str = Field(description="Agent's system prompt")
    relevant_state: dict = Field(description="Relevant project state")
    recent_messages: List[AgentMessage] = Field(description="Recent conversation messages")
    current_task: str = Field(description="Current task description")
    context_limit: int = Field(default=2000, ge=100, le=100000, description="Token limit")


class StateManager:
    """Manages project state storage with validation and error handling."""

    # Valid agent roles for validation
    VALID_AGENTS: Set[str] = {"pm", "manager", "engineer", "tester", "user"}
    VALID_PHASES: Set[str] = {
        "requirements",
        "architecture",
        "implementation",
        "testing",
        "complete",
        "waiting_user",
    }

    def __init__(self) -> None:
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

        Raises:
            ValueError: If session_id already exists or requirement is invalid
        """
        if session_id in self.states:
            raise ValueError(f"Session {session_id} already exists")

        if not requirement or not requirement.strip():
            raise ValueError("requirement cannot be empty")

        state = ProjectState(session_id=session_id, requirement=requirement.strip())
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

    def get_state_or_error(self, session_id: str) -> ProjectState:
        """
        Get state by session ID or raise error.

        Args:
            session_id: Session identifier

        Returns:
            ProjectState: The requested state

        Raises:
            KeyError: If session_id not found
        """
        state = self.get_state(session_id)
        if state is None:
            raise KeyError(f"Session {session_id} not found")
        return state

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
            ValueError: If update field is invalid
        """
        state = self.get_state_or_error(session_id)
        state_dict = state.model_dump()

        # Validate update fields
        valid_fields = ProjectState.model_fields.keys()
        for key in updates.keys():
            if key not in valid_fields:
                raise ValueError(f"Invalid field: {key}. Valid fields: {list(valid_fields)}")

        # Update fields
        for key, value in updates.items():
            if key in state_dict:
                state_dict[key] = value

        # Update timestamp
        state_dict["last_updated"] = datetime.now(timezone.utc)

        # Create new ProjectState with updates (will trigger validation)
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
            message: AgentMessage (already validated by Pydantic)

        Raises:
            KeyError: If session_id not found
        """
        state = self.get_state_or_error(session_id)

        # Message is already validated by Pydantic type system
        state.conversation.append(message)
        state.last_updated = datetime.now(timezone.utc)

    def delete_state(self, session_id: str) -> bool:
        """
        Delete state for session.

        Args:
            session_id: Session identifier

        Returns:
            True if session was deleted, False if it didn't exist
        """
        if session_id in self.states:
            del self.states[session_id]
            return True
        return False

    def list_sessions(self) -> List[str]:
        """
        List all active session IDs.

        Returns:
            List of session IDs
        """
        return list(self.states.keys())

    @property
    def session_count(self) -> int:
        """Get count of active sessions.

        Returns:
            Number of active sessions
        """
        return len(self.states)


class StateTransitionValidator:
    """Validates state transitions for correctness and consistency."""

    # Valid phase transitions
    VALID_PHASE_TRANSITIONS: Dict[str, Set[str]] = {
        "requirements": {"architecture", "waiting_user", "complete"},
        "architecture": {"implementation", "waiting_user", "complete"},
        "implementation": {"testing", "waiting_user", "complete"},
        "testing": {"complete", "waiting_user", "implementation"},
        "waiting_user": {"requirements", "architecture", "implementation", "testing", "complete"},
        "complete": set(),  # Terminal state
    }

    # Required artifacts for each phase
    PHASE_REQUIREMENTS: Dict[str, List[str]] = {
        "requirements": [],
        "architecture": ["prd"],
        "implementation": ["prd", "architecture"],
        "testing": ["prd", "architecture", "code_files"],
        "complete": ["prd", "architecture", "code_files"],  # tests not strictly required
    }

    @classmethod
    def validate_phase_transition(
        cls,
        current_phase: str,
        new_phase: str,
        state: ProjectState,
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate that a phase transition is valid.

        Args:
            current_phase: Current phase
            new_phase: Target phase
            state: Current project state

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check if phases are valid
        if current_phase not in cls.VALID_PHASE_TRANSITIONS:
            return False, f"Invalid current phase: {current_phase}"

        if new_phase not in cls.VALID_PHASE_TRANSITIONS:
            return False, f"Invalid target phase: {new_phase}"

        # Check if transition is allowed
        allowed_targets = cls.VALID_PHASE_TRANSITIONS[current_phase]
        if new_phase not in allowed_targets:
            return False, f"Cannot transition from {current_phase} to {new_phase}"

        # Check if current phase requirements are met before transitioning
        if new_phase != "complete" and new_phase != "waiting_user":
            required_artifacts = cls.PHASE_REQUIREMENTS.get(new_phase, [])
            missing = cls._check_missing_artifacts(state, required_artifacts)
            if missing:
                return False, f"Missing required artifacts for {new_phase}: {missing}"

        # Special validation for completion
        if new_phase == "complete":
            # Check for required artifacts (not phase which would be changed)
            required = ["prd", "architecture", "code_files", "tests"]
            missing = cls._check_missing_artifacts(state, required)
            if missing:
                return False, f"Cannot mark complete: missing required artifacts: {missing}"

        return True, None

    @classmethod
    def _check_missing_artifacts(
        cls, state: ProjectState, required: List[str]
    ) -> List[str]:
        """
        Check for missing required artifacts.

        Args:
            state: Current project state
            required: List of required artifact names

        Returns:
            List of missing artifact names
        """
        missing = []

        for artifact in required:
            if artifact == "prd" and not state.prd:
                missing.append("prd")
            elif artifact == "architecture" and not state.architecture:
                missing.append("architecture")
            elif artifact == "code_files" and not state.code_files:
                missing.append("code_files")
            elif artifact == "tests" and not state.tests:
                missing.append("tests")

        return missing

    @classmethod
    def validate_action_for_phase(
        cls,
        action: str,
        current_phase: str,
        state: ProjectState,
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate that an action is appropriate for the current phase.

        Args:
            action: Action to validate
            current_phase: Current development phase
            state: Current project state

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Define valid actions per phase
        phase_actions: Dict[str, Set[str]] = {
            "requirements": {"clarify", "produce_prd", "handoff", "ask_question"},
            "architecture": {
                "design_architecture",
                "approve",
                "request_changes",
                "handoff",
                "clarify",
            },
            "implementation": {
                "write_code",
                "refactor",
                "approve",
                "request_changes",
                "handoff",
            },
            "testing": {
                "write_tests",
                "review_code",
                "report_issues",
                "approve",
                "request_fixes",
                "handoff",
            },
            "complete": {"complete"},
            "waiting_user": set(),  # Any action allowed when waiting for user
        }

        valid_actions = phase_actions.get(current_phase, set())

        # If waiting for user, allow any action
        if current_phase == "waiting_user":
            return True, None

        if action not in valid_actions:
            return False, f"Action '{action}' not valid in phase '{current_phase}'"

        # Additional validation for specific actions
        if action == "produce_prd" and state.prd:
            return False, "PRD already exists"

        if action == "design_architecture" and state.architecture:
            return False, "Architecture already exists"

        if action == "complete" and not state.is_complete:
            return False, "Cannot complete: missing required artifacts"

        return True, None

    @classmethod
    def validate_state_consistency(cls, state: ProjectState) -> Tuple[bool, List[str]]:
        """
        Validate overall state consistency.

        Args:
            state: Project state to validate

        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []

        # Check phase matches artifacts
        if state.prd and state.active_phase == "requirements":
            issues.append("PRD exists but phase is still 'requirements'")

        if state.architecture and state.active_phase in ("requirements", "architecture"):
            if state.active_phase == "requirements":
                issues.append("Architecture exists but phase is 'requirements'")

        if state.code_files and state.active_phase in ("requirements", "architecture"):
            issues.append(f"Code files exist but phase is '{state.active_phase}'")

        if state.tests and state.active_phase in ("requirements", "architecture", "implementation"):
            issues.append(f"Tests exist but phase is '{state.active_phase}'")

        # Check conversation has messages
        if not state.conversation and state.active_phase != "requirements":
            issues.append("No conversation history but phase is not 'requirements'")

        # Check for orphaned artifacts (missing dependencies)
        if state.code_files and not state.architecture:
            issues.append("Code files exist without architecture")

        if state.tests and not state.code_files:
            issues.append("Tests exist without code files")

        return len(issues) == 0, issues

