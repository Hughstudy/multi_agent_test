"""Main orchestrator for multi-agent system."""

import logging
import uuid
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

from src.agents.base import BaseAgent
from src.agents.pm import ProductManagerAgent
from src.agents.manager import TechnicalManagerAgent
from src.agents.engineer import SoftwareEngineerAgent
from src.agents.tester import QATesterAgent
from src.core.state import ProjectState, AgentMessage, AgentAction, StateManager
from src.core.exceptions import StateError, RoutingError
from src.core.retry import RetryManager, RetryConfig, RetryStrategy
from src.orchestrator.router import Router
from src.orchestrator.flow_manager import FlowManager
from src.llm.client import LLMClient
from src.agents.metrics import get_metrics_collector

logger = logging.getLogger(__name__)


class Orchestrator:
    """Main orchestrator for multi-agent system.

    Coordinates agent interactions, manages conversation flow, and handles
    state transitions throughout the development process.
    """

    # Configuration constants
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 1.0  # seconds
    SESSION_TIMEOUT = timedelta(hours=24)

    def __init__(
        self,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        session_timeout: timedelta = SESSION_TIMEOUT,
        enable_metrics: bool = True,
    ):
        """Initialize orchestrator with all agents and components.

        Args:
            max_retries: Maximum number of retry attempts for failed operations
            retry_delay: Delay between retry attempts in seconds
            session_timeout: Duration before a session expires
            enable_metrics: Whether to enable metrics collection
        """
        self.llm_client = LLMClient()
        self.agents: dict[str, BaseAgent] = {
            "pm": ProductManagerAgent(self.llm_client),
            "manager": TechnicalManagerAgent(self.llm_client),
            "engineer": SoftwareEngineerAgent(self.llm_client),
            "tester": QATesterAgent(self.llm_client),
        }
        self.router = Router()
        self.flow_manager = FlowManager()
        self.state_manager = StateManager()
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.session_timeout = session_timeout
        self._handoff_history: Dict[str, list] = {}  # session_id -> list of handoffs
        self.enable_metrics = enable_metrics
        self.metrics_collector = get_metrics_collector() if enable_metrics else None

    async def start_session(self, requirement: str) -> str:
        """
        Start a new development session.

        Args:
            requirement: User's initial requirement

        Returns:
            session_id: Unique identifier for session

        Raises:
            StateError: If session creation fails
        """
        try:
            session_id = str(uuid.uuid4())
            self.state_manager.create_state(session_id, requirement)

            # Initialize handoff history for this session
            self._handoff_history[session_id] = []

            # Initialize metrics for this session
            if self.metrics_collector:
                self.metrics_collector.start_session(session_id)

            initial_message = AgentMessage(
                agent="user",
                role="user",
                content=requirement,
            )

            self.state_manager.add_message(session_id, initial_message)

            if self.metrics_collector:
                self.metrics_collector.record_message(session_id, initial_message)

            logger.info(f"Started session {session_id} with requirement: {requirement[:100]}...")

            return session_id
        except Exception as e:
            logger.error(f"Failed to start session: {str(e)}")
            raise StateError(f"Failed to start session: {str(e)}") from e

    def _check_session_timeout(self, state: ProjectState) -> None:
        """Check if session has expired.

        Args:
            state: Current project state

        Raises:
            StateError: If session has expired
        """
        if state.created_at:
            age = datetime.now(timezone.utc) - state.created_at
            if age > self.session_timeout:
                raise StateError(
                    f"Session expired after {age}",
                    session_id=state.session_id,
                )

    def _record_handoff(self, session_id: str, from_agent: str, to_agent: str, reason: str = "") -> None:
        """Record agent handoff for tracking.

        Args:
            session_id: Session identifier
            from_agent: Agent handing off
            to_agent: Agent receiving handoff
            reason: Reason for handoff
        """
        if session_id not in self._handoff_history:
            self._handoff_history[session_id] = []

        handoff = {
            "from": from_agent,
            "to": to_agent,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._handoff_history[session_id].append(handoff)
        logger.debug(f"Handoff recorded: {from_agent} -> {to_agent} ({reason})")

    def get_handoff_history(self, session_id: str) -> list:
        """Get handoff history for a session.

        Args:
            session_id: Session identifier

        Returns:
            List of handoff records
        """
        return self._handoff_history.get(session_id, [])

    async def process_message(
        self,
        session_id: str,
        message: str,
        sender: str = "user",
    ) -> AgentAction:
        """
        Process a message in a session with retry logic.

        Args:
            session_id: Session identifier
            message: Message content
            sender: Who sent the message (default: "user")

        Returns:
            AgentAction: Resulting action

        Raises:
            StateError: If session not found or expired
            RoutingError: If agent routing fails
        """
        state = self.state_manager.get_state(session_id)

        if state is None:
            raise StateError(f"Session not found: {session_id}", session_id=session_id)

        # Check session timeout
        self._check_session_timeout(state)

        # Determine current agent
        current_agent = self._determine_current_agent(sender, message, state)

        if current_agent is None:
            return AgentAction(
                thought="Conversation complete",
                action="complete",
                content="Project is complete",
            )

        # Add user message if sender is user
        if sender == "user":
            user_message = AgentMessage(
                agent="user",
                role="user",
                content=message,
            )
            self.state_manager.add_message(session_id, user_message)
            if self.metrics_collector:
                self.metrics_collector.record_message(session_id, user_message)

        # Build collaboration context for better agent awareness
        collaboration_context = None
        handoff_history = self.get_handoff_history(session_id)
        if handoff_history:
            from src.agents.collaboration import build_collaboration_context

            collab_ctx = build_collaboration_context(state, current_agent, handoff_history)
            collaboration_context = collab_ctx.get_collaboration_summary()

        # Process the message through the agent with centralized retry logic
        start_time = time.time()

        # Configure retry for this operation
        retry_config = RetryConfig(
            max_retries=self.max_retries,
            initial_delay=self.retry_delay,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            jitter=True,
        )

        # Execute with retry and circuit breaker
        action = await RetryManager.execute(
            _process_agent_message,
            agent=self.agents[current_agent],
            message=message,
            state=state,
            flow_manager=self.flow_manager,
            collaboration_context=collaboration_context,
            config=retry_config,
            circuit_breaker_key=f"agent:{current_agent}",
        )

        # Validate the action is allowed for this agent
        try:
            self.router.validate_agent_action(current_agent, action)
        except RoutingError:
            # Routing errors should not be retried
            raise

        response_time = time.time() - start_time

        # Record agent response
        agent_message = AgentMessage(
            agent=current_agent,
            role="assistant",
            content=action.content,
            metadata={"action": action.action},
        )
        self.state_manager.add_message(session_id, agent_message)

        if self.metrics_collector:
            self.metrics_collector.record_message(session_id, agent_message)
            self.metrics_collector.record_action(
                session_id, current_agent, action, response_time
            )

        # Record handoff if target_agent specified
        if action.target_agent and action.target_agent != current_agent:
            self._record_handoff(
                session_id,
                current_agent,
                action.target_agent,
                action.action,
            )

        # Update state based on action
        old_phase = state.active_phase
        self._update_state_from_action(session_id, state, action)
        new_phase = state.active_phase

        if self.metrics_collector and old_phase != new_phase:
            self.metrics_collector.record_phase_transition(
                session_id, old_phase, new_phase
            )

        logger.debug(f"Session {session_id}: Agent {current_agent} action {action.action}")

        return action

    def _determine_current_agent(
        self, sender: str, message: str, state: ProjectState
    ) -> Optional[str]:
        """Determine which agent should process the message."""
        if sender == "user":
            current_agent = self.router.determine_next_agent("user", None, state)
            return current_agent if current_agent else "pm"
        return sender

    def _update_state_from_action(
        self, session_id: str, state: ProjectState, action: AgentAction
    ) -> None:
        """Update project state based on agent action."""
        updates: dict = {}

        # Update artifacts based on action type
        if action.action == "produce_prd" and action.content:
            updates["prd"] = action.content
            updates["needs_clarification"] = False

        elif action.action == "design_architecture" and action.content:
            updates["architecture"] = action.content

        elif action.action == "write_code" and action.file_updates:
            updates["code_files"] = {**state.code_files, **action.file_updates}

        elif action.action == "write_tests" and action.file_updates:
            updates["tests"] = {**state.tests, **action.file_updates}

        elif action.action == "clarify":
            updates["needs_clarification"] = True

        # Update phase
        if action.action == "complete":
            updates["active_phase"] = "complete"
        else:
            new_phase = self.flow_manager.update_phase(state, action)
            updates["active_phase"] = new_phase

        if updates:
            self.state_manager.update_state(session_id, updates)

    async def get_state(self, session_id: str) -> ProjectState:
        """
        Get current state of a session.

        Args:
            session_id: Session identifier

        Returns:
            Current project state

        Raises:
            StateError: If session not found
        """
        state = self.state_manager.get_state(session_id)

        if state is None:
            raise StateError(f"Session not found: {session_id}", session_id=session_id)

        return state

    async def continue_conversation(self, session_id: str) -> Optional[AgentAction]:
        """
        Continue conversation automatically.

        Determines the next agent based on the last message and action,
        then sends a continuation message.

        Args:
            session_id: Session identifier

        Returns:
            AgentAction if conversation continues, None if complete

        Raises:
            StateError: If session not found
        """
        state = await self.get_state(session_id)

        if not self.router.should_continue(state):
            return None

        if state.active_phase == "complete":
            return None

        if not state.conversation:
            return None

        # Get last message details
        last_message = state.conversation[-1]
        last_agent = last_message.agent

        if last_agent == "user":
            next_agent = "pm"
        else:
            # Infer action from metadata to avoid creating dummy AgentAction
            last_action = last_message.metadata.get("action", "")
            next_agent = self._infer_next_agent(last_agent, last_action, state)

        if next_agent is None or next_agent == "user":
            return None

        continue_message = "Continue with your task."

        # Record handoff for automatic continuation
        self._record_handoff(session_id, last_agent, next_agent, "auto_continue")

        return await self.process_message(session_id, continue_message, next_agent)

    async def get_session_summary(self, session_id: str) -> Dict[str, Any]:
        """Get summary of session including handoff history.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary with session summary including:
            - session_id: Session identifier
            - requirement: Original requirement
            - active_phase: Current phase
            - progress: Progress (0.0-1.0)
            - message_count: Number of messages
            - handoffs: List of handoff records
            - artifacts: Dictionary of produced artifacts
            - metrics: Session metrics if available

        Raises:
            StateError: If session not found
        """
        state = await self.get_state(session_id)

        summary = {
            "session_id": state.session_id,
            "requirement": state.requirement,
            "active_phase": state.active_phase,
            "progress": self.flow_manager.get_phase_progress(state),
            "message_count": len(state.conversation),
            "handoffs": self.get_handoff_history(session_id),
            "artifacts": {
                "prd": bool(state.prd),
                "architecture": bool(state.architecture),
                "code_files": list(state.code_files.keys()),
                "tests": list(state.tests.keys()),
            },
            "created_at": state.created_at.isoformat(),
            "updated_at": state.updated_at.isoformat(),
        }

        # Add metrics if available
        if self.metrics_collector:
            metrics_summary = self.metrics_collector.get_session_summary(session_id)
            if metrics_summary:
                summary["metrics"] = metrics_summary

        return summary

    async def get_session_metrics(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed metrics for a session.

        Args:
            session_id: Session identifier

        Returns:
            Session metrics dict or None if not available
        """
        if not self.metrics_collector:
            return None
        return self.metrics_collector.get_session_summary(session_id)

    def get_global_metrics(self) -> Optional[Dict[str, Any]]:
        """Get global metrics across all sessions.

        Returns:
            Global metrics dict or None if metrics disabled
        """
        if not self.metrics_collector:
            return None
        return self.metrics_collector.get_global_metrics()

    def _infer_next_agent(
        self, last_agent: str, last_action: str, state: ProjectState
    ) -> Optional[str]:
        """Infer next agent based on last agent and action."""
        # Create minimal action for routing decisions
        action = AgentAction(
            thought="",
            action=last_action or "handoff",
            content="",
        )
        return self.router.determine_next_agent(last_agent, action, state)


async def _process_agent_message(
    agent: BaseAgent,
    message: str,
    state: ProjectState,
    flow_manager,
    collaboration_context: Optional[str] = None,
) -> AgentAction:
    """Process message through an agent with context compression.

    Args:
        agent: The agent to process the message
        message: The message to process
        state: Current project state
        flow_manager: Flow manager for context compression
        collaboration_context: Optional collaboration context

    Returns:
        AgentAction: The action taken by the agent
    """
    conversation_history = state.conversation.copy()

    if flow_manager.should_compress_context(state.conversation):
        conversation_history = flow_manager.compress_context(state.conversation)

    return await agent.process(message, state, conversation_history, collaboration_context)
