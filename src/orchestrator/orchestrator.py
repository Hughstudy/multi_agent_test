"""Main orchestrator for multi-agent system."""

import uuid
from typing import Optional

from src.agents.base import BaseAgent
from src.agents.pm import ProductManagerAgent
from src.agents.manager import TechnicalManagerAgent
from src.agents.engineer import SoftwareEngineerAgent
from src.agents.tester import QATesterAgent
from src.core.state import ProjectState, AgentMessage, AgentAction, StateManager
from src.orchestrator.router import Router
from src.orchestrator.flow_manager import FlowManager
from src.llm.client import LLMClient


class Orchestrator:
    """Main orchestrator for multi-agent system."""

    def __init__(self):
        """Initialize orchestrator with all agents and components."""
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

    async def start_session(self, requirement: str) -> str:
        """
        Start a new development session.

        Args:
            requirement: User's initial requirement

        Returns:
            session_id: Unique identifier for session
        """
        session_id = str(uuid.uuid4())
        self.state_manager.create_state(session_id, requirement)

        initial_message = AgentMessage(
            agent="user",
            role="user",
            content=requirement,
        )

        self.state_manager.add_message(session_id, initial_message)

        return session_id

    async def process_message(
        self,
        session_id: str,
        message: str,
        sender: str = "user",
    ) -> AgentAction:
        """
        Process a message in a session.

        Args:
            session_id: Session identifier
            message: Message content
            sender: Who sent the message (default: "user")

        Returns:
            AgentAction: Resulting action
        """
        state = self.state_manager.get_state(session_id)

        if state is None:
            raise ValueError(f"Session not found: {session_id}")

        if sender == "user":
            user_message = AgentMessage(
                agent="user",
                role="user",
                content=message,
            )
            self.state_manager.add_message(session_id, user_message)

            current_agent = self.router.determine_next_agent("user", None, state)
            if current_agent is None:
                current_agent = "pm"
        else:
            current_agent = sender

        if current_agent is None:
            return AgentAction(
                thought="Conversation complete",
                action="complete",
                content="Project is complete",
            )

        agent = self.agents[current_agent]

        conversation_history = state.conversation.copy()

        if self.flow_manager.should_compress_context(state.conversation):
            conversation_history = self.flow_manager.compress_context(state.conversation)

        action = await agent.process(message, state, conversation_history)

        agent_message = AgentMessage(
            agent=current_agent,
            role="assistant",
            content=action.content,
            metadata={"action": action.action},
        )

        self.state_manager.add_message(session_id, agent_message)

        updates: dict = {}

        if action.action == "produce_prd" and action.content:
            updates["prd"] = action.content

        if action.action == "design_architecture" and action.content:
            updates["architecture"] = action.content

        if action.action == "write_code" and action.file_updates:
            updates["code_files"] = {**state.code_files, **action.file_updates}

        if action.action == "write_tests" and action.file_updates:
            updates["tests"] = {**state.tests, **action.file_updates}

        if action.action == "clarify":
            updates["needs_clarification"] = True

        if action.action == "complete":
            updates["active_phase"] = "complete"
        else:
            new_phase = self.flow_manager.update_phase(state, action)
            updates["active_phase"] = new_phase

        self.state_manager.update_state(session_id, updates)

        return action

    async def get_state(self, session_id: str) -> ProjectState:
        """
        Get current state of a session.

        Args:
            session_id: Session identifier

        Returns:
            Current project state

        Raises:
            ValueError: If session not found
        """
        state = self.state_manager.get_state(session_id)

        if state is None:
            raise ValueError(f"Session not found: {session_id}")

        return state

    async def continue_conversation(self, session_id: str) -> Optional[AgentAction]:
        """
        Continue conversation automatically.

        Args:
            session_id: Session identifier

        Returns:
            AgentAction if conversation continues, None if complete
        """
        state = await self.get_state(session_id)

        if not self.router.should_continue(state):
            return None

        if state.active_phase == "complete":
            return None

        if not state.conversation:
            return None

        last_agent = None
        if state.conversation:
            last_message = state.conversation[-1]
            last_agent = last_message.agent

        if last_agent == "user":
            next_agent = "pm"
        else:
            last_action = state.conversation[-1].metadata.get("action", "")
            action_obj = AgentAction(
                thought="dummy",
                action=last_action if last_action else "handoff",
                content="",
            )
            next_agent = self.router.determine_next_agent(
                last_agent if last_agent else "pm", action_obj, state
            )

        if next_agent is None or next_agent == "user":
            return None

        continue_message = "Continue with your task."

        return await self.process_message(session_id, continue_message, next_agent)
