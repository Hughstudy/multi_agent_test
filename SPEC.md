# Multi-Agent Orchestrator - Architecture Specification

## Overview

This document defines the complete architecture, API contracts, and module integration specifications for the multi-agent orchestrator system.

## Table of Contents

1. [System Architecture](#system-architecture)
2. [Data Models](#data-models)
3. [Agent Specification](#agent-specification)
4. [Orchestrator API](#orchestrator-api)
5. [Module Contracts](#module-contracts)
6. [Frontend Backend API](#frontend-backend-api)
7. [File Output Specification](#file-output-specification)
8. [Error Handling](#error-handling)

---

## System Architecture

### High-Level Components

```
┌─────────────────────────────────────────────────────────────┐
│                       Web Frontend                          │
│                    (HTML/CSS/JS + WebSocket)                │
└────────────────────────────┬────────────────────────────────┘
                             │ WebSocket/HTTP
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                          │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              REST API Endpoints                       │  │
│  │  - POST /api/chat (start conversation)               │  │
│  │  - GET /api/state/{session_id} (get state)           │  │
│  │  - GET /api/files/{session_id} (download files)      │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │           WebSocket Endpoint /ws/chat                │  │
│  └────────────────────────────┬─────────────────────────┘  │
└───────────────────────────────┼─────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────┐
│                   Orchestrator                               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    Router                             │  │
│  │  - Determines next agent based on action             │  │
│  │  - Handles dynamic routing logic                    │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                  Flow Manager                         │  │
│  │  - Manages conversation phases                        │  │
│  │  - Handles agent handoffs                             │  │
│  │  - Triggers context compression                      │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────┬────────────────────────────────────────┘
                     │
         ┌───────────┼───────────┐
         ▼           ▼           ▼
┌─────────────┐ ┌─────────┐ ┌─────────┐
│    Agents   │ │  State   │ │  LLM    │
│  PM/MGR/    │ │  Store   │ │ Client  │
│  ENG/TST    │ │          │ │         │
└─────────────┘ └─────────┘ └─────────┘
       │              │           │
       └──────────────┼───────────┘
                      ▼
               ┌─────────────┐
               │  File       │
               │  Writer     │
               └─────────────┘
```

### Module Dependencies

```
main.py
  ├─> orchestrator.orchestrator
  │     ├─> agents.base (import all agents)
  │     ├─> orchestrator.router
  │     ├─> orchestrator.flow_manager
  │     ├─> core.state
  │     └─> llm.client
  ├─> output.writer
  └─> core.state

agents.base
  ├─> llm.client
  ├─> core.state
  └─> core.context_manager

orchestrator.router
  └─> core.state

orchestrator.flow_manager
  ├─> core.state
  └─> core.context_manager

output.writer
  └─> output.templates
```

---

## Data Models

### Core Models (Pydantic)

```python
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Literal
from datetime import datetime, timezone

class AgentMessage(BaseModel):
    """Message in agent conversation"""
    agent: str  # "pm", "manager", "engineer", "tester", "user"
    role: Literal["user", "assistant"] = Field(description="Message role")
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, str] = Field(default_factory=dict)

class AgentAction(BaseModel):
    """Action taken by an agent"""
    thought: str = Field(description="Brief reasoning for action")
    action: Literal[
        "produce_prd", "ask_question", "handoff", "complete",
        "design_architecture", "write_code", "review_code",
        "write_tests", "report_issues", "approve", "request_fixes",
        "clarify", "review"
    ]
    target_agent: Optional[Literal["pm", "manager", "engineer", "tester", "user"]]
    content: str = Field(description="Main output/response")
    file_updates: Dict[str, str] = Field(default_factory=dict)
    next_steps: List[str] = Field(default_factory=list)
    questions: List[str] = Field(default_factory=list)

class ProjectState(BaseModel):
    """Complete project state"""
    session_id: str
    requirement: Optional[str] = None
    prd: Optional[str] = None
    architecture: Optional[str] = None
    code_files: Dict[str, str] = Field(default_factory=dict)
    tests: Dict[str, str] = Field(default_factory=dict)
    conversation: List[AgentMessage] = Field(default_factory=list)
    active_phase: Literal[
        "requirements", "architecture", "implementation",
        "testing", "complete", "waiting_user"
    ] = "requirements"
    needs_clarification: bool = False
    last_updated: datetime = Field(default_factory=datetime.utcnow)

class SessionRequest(BaseModel):
    """Request to start a new session"""
    requirement: str = Field(description="User's initial requirement")

class WebSocketMessage(BaseModel):
    """Message sent over WebSocket"""
    type: Literal[
        "message", "agent_action", "state_update",
        "file_update", "error", "complete"
    ]
    data: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)
```

### Agent Context

```python
class AgentContext(BaseModel):
    """Compact context for agent"""
    role: str
    system_prompt: str
    relevant_state: dict
    recent_messages: List[AgentMessage]
    current_task: str
    context_limit: int = 2000
```

---

## Agent Specification

### Base Agent Interface

```python
from abc import ABC, abstractmethod
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.llm.client import LLMClient

class BaseAgent(ABC):
    """Base class for all agents"""
    
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client
        self.role: str
        self.system_prompt: str
        self.context_limit: int = 2000
    
    @abstractmethod
    def get_role(self) -> str:
        """Return agent role identifier"""
        pass
    
    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return agent's system prompt"""
        pass
    
    @abstractmethod
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage]
    ) -> AgentAction:
        """
        Process input and return action
        
        Args:
            input_message: Current message to process
            state: Current project state
            conversation_history: Recent conversation history
        
        Returns:
            AgentAction with next step
        """
        pass
    
    def _build_context(
        self,
        state: ProjectState,
        conversation_history: List[AgentMessage],
        task: str
    ) -> str:
        """
        Build compact context string for agent LLM calls.

        Args:
            state: Current project state
            conversation_history: Recent messages
            task: Current task description

        Returns:
            str: Formatted context string for LLM messages
        """
        pass

    def _compress_history(
        self,
        history: List[AgentMessage]
    ) -> str:
        """Compress conversation history"""
        pass
```

### Product Manager Agent

```python
class ProductManagerAgent(BaseAgent):
    """Product Manager Agent"""
    
    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "pm"
        self.system_prompt = """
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
"""
    
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage]
    ) -> AgentAction:
        """
        Process user input or conversation
        
        Returns action with:
        - clarify: Ask user questions
        - produce_prd: Generate PRD document
        - handoff: Pass to manager
        """
        pass
```

### Technical Manager Agent

```python
class TechnicalManagerAgent(BaseAgent):
    """Technical Manager Agent"""
    
    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "manager"
        self.system_prompt = """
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
"""
    
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage]
    ) -> AgentAction:
        pass
```

### Software Engineer Agent

```python
class SoftwareEngineerAgent(BaseAgent):
    """Software Engineer Agent"""
    
    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "engineer"
        self.system_prompt = """
You are a Software Engineer. Your role is to:
1. Design system architecture
2. Write production-style Python code
3. Organize code by modules/features
4. Follow Python best practices

Code Standards:
- Use type hints on all functions
- Write docstrings (Google style)
- Follow PEP 8 formatting
- Structure: feature/module-based organization
- Simple but well-structured code

Architecture Document Structure:
- System Overview
- Module/Component breakdown
- Dependencies and relationships
- Technology choices
- File structure

Guidelines:
- Start with clear architecture
- Write simple, readable code
- Include error handling
- Use Pythonic patterns
- Organize by feature/module

Actions:
- design_architecture: Create architecture doc
- write_code: Generate Python code
- refactor: Revise based on feedback
- handoff: Pass to tester
"""
    
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage]
    ) -> AgentAction:
        pass
```

### QA Tester Agent

```python
class QATesterAgent(BaseAgent):
    """QA Tester Agent"""
    
    def __init__(self, llm_client: LLMClient):
        super().__init__(llm_client)
        self.role = "tester"
        self.system_prompt = """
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
"""
    
    async def process(
        self,
        input_message: str,
        state: ProjectState,
        conversation_history: List[AgentMessage]
    ) -> AgentAction:
        pass
```

---

## Orchestrator API

### Main Orchestrator Class

```python
from typing import Dict, Optional
from src.core.state import ProjectState, AgentMessage, AgentAction
from src.agents.base import BaseAgent
from src.llm.client import LLMClient

class Orchestrator:
    """Main orchestrator for multi-agent system

    Note: Files are stored in-memory in ProjectState during agent conversations.
    FileWriter is used by the API layer to persist files when requested.
    """

    def __init__(self):
        """Initialize orchestrator with all agents and components."""
        self.agents: Dict[str, BaseAgent] = {}
        self.router = Router()
        self.flow_manager = FlowManager()
        self.state_manager = StateManager()
        self.llm_client = LLMClient()
    
    async def start_session(self, requirement: str) -> str:
        """
        Start a new development session
        
        Args:
            requirement: User's initial requirement
        
        Returns:
            session_id: Unique identifier for the session
        """
        pass
    
    async def process_message(
        self,
        session_id: str,
        message: str,
        sender: str = "user"
    ) -> AgentAction:
        """
        Process a message in a session
        
        Args:
            session_id: Session identifier
            message: Message content
            sender: Who sent the message (default: "user")
        
        Returns:
            AgentAction: Resulting action
        """
        pass
    
    async def get_state(self, session_id: str) -> ProjectState:
        """Get current state of a session"""
        pass
    
    async def continue_conversation(self, session_id: str) -> Optional[AgentAction]:
        """
        Continue conversation automatically
        
        Args:
            session_id: Session identifier
        
        Returns:
            AgentAction if conversation continues, None if complete
        """
        pass
```

### Router Class

```python
class Router:
    """Routes messages between agents"""
    
    def determine_next_agent(
        self,
        current_agent: str,
        action: AgentAction,
        state: ProjectState
    ) -> Optional[str]:
        """
        Determine next agent based on current state and action
        
        Args:
            current_agent: Current agent role
            action: Action taken by current agent
            state: Current project state
        
        Returns:
            Next agent role or None (conversation complete)
        """
        pass
    
    def should_continue(self, state: ProjectState) -> bool:
        """
        Determine if conversation should continue
        
        Args:
            state: Current project state
        
        Returns:
            True if should continue, False if complete
        """
        pass
```

### Flow Manager Class

```python
class FlowManager:
    """Manages conversation flow and phases"""
    
    def update_phase(self, state: ProjectState, action: AgentAction) -> str:
        """
        Update active phase based on action
        
        Args:
            state: Current project state
            action: Action taken
        
        Returns:
            New phase name
        """
        pass
    
    def should_compress_context(
        self,
        conversation: List[AgentMessage]
    ) -> bool:
        """Determine if context needs compression"""
        pass
    
    def compress_context(
        self,
        conversation: List[AgentMessage],
        limit: int = 2000
    ) -> List[AgentMessage]:
        """Compress conversation context"""
        pass
```

---

## Module Contracts

### LLM Client Module (`src/llm/client.py`)

```python
class LLMClient:
    """DeepSeek LLM client using OpenAI SDK"""

    def __init__(self):
        """
        Initialize LLM client with settings from config.

        Configuration is loaded from environment variables via get_settings():
        - openai_api_key: DeepSeek API key
        - openai_base_url: API base URL (default: https://api.deepseek.com)
        - model_name: Model name to use (default: deepseek-chat)
        """
        pass
    
    async def chat_completion(
        self,
        messages: List[dict],
        temperature: float = 0.7,
        max_tokens: int = 2000
    ) -> str:
        """
        Get chat completion from LLM
        
        Args:
            messages: List of message dicts with role and content
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
        
        Returns:
            Generated text response
        """
        pass
    
    async def structured_completion(
        self,
        messages: List[dict],
        response_schema: dict,
        temperature: float = 0.7
    ) -> dict:
        """
        Get structured JSON completion from LLM
        
        Args:
            messages: List of message dicts
            response_schema: Expected JSON schema
            temperature: Sampling temperature
        
        Returns:
            Parsed JSON response matching schema
        """
        pass
```

### State Manager Module (`src/core/state.py`)

```python
class StateManager:
    """Manages project state storage"""

    def __init__(self):
        self.states: Dict[str, ProjectState] = {}

    def create_state(self, session_id: str, requirement: str) -> ProjectState:
        """Create new state for session"""
        pass

    def get_state(self, session_id: str) -> Optional[ProjectState]:
        """Get state by session ID"""
        pass

    def update_state(
        self,
        session_id: str,
        updates: dict
    ) -> ProjectState:
        """Update state with partial updates"""
        pass

    def add_message(
        self,
        session_id: str,
        message: AgentMessage
    ) -> None:
        """Add message to conversation history"""
        pass

    def delete_state(self, session_id: str) -> None:
        """Delete state for session"""
        pass

    def list_sessions(self) -> List[str]:
        """List all active session IDs"""
        pass
```

### Context Manager Module (`src/core/context_manager.py`)

```python
class ContextManager:
    """Manages context compression"""
    
    def build_agent_context(
        self,
        state: ProjectState,
        agent_role: str,
        recent_history: List[AgentMessage],
        task: str
    ) -> AgentContext:
        """
        Build compact context for agent
        
        Args:
            state: Current project state
            agent_role: Role of the agent
            recent_history: Recent messages
            task: Current task description
        
        Returns:
            Compact AgentContext
        """
        pass
    
    def summarize_history(
        self,
        history: List[AgentMessage]
    ) -> str:
        """Summarize older conversation history"""
        pass
    
    def extract_relevant_state(
        self,
        state: ProjectState,
        agent_role: str
    ) -> dict:
        """Extract state relevant to agent role"""
        pass
    
    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text"""
        pass
```

### File Writer Module (`src/output/writer.py`)

```python
class FileWriter:
    """Writes generated files to disk"""
    
    def __init__(self, output_dir: str = "output"):
        """
        Initialize file writer
        
        Args:
            output_dir: Base output directory
        """
        pass
    
    def write_prd(self, session_id: str, prd: str) -> str:
        """
        Write PRD to file
        
        Args:
            session_id: Session identifier
            prd: PRD content
        
        Returns:
            File path
        """
        pass
    
    def write_architecture(self, session_id: str, architecture: str) -> str:
        """Write architecture document"""
        pass
    
    def write_code(self, session_id: str, code_files: Dict[str, str]) -> List[str]:
        """
        Write Python code files
        
        Args:
            session_id: Session identifier
            code_files: Dict of filepath -> content
        
        Returns:
            List of file paths written
        """
        pass
    
    def write_tests(self, session_id: str, tests: Dict[str, str]) -> List[str]:
        """Write pytest test files"""
        pass
    
    def get_all_files(self, session_id: str) -> Dict[str, str]:
        """
        Get all generated files
        
        Returns:
            Dict of filepath -> content
        """
        pass
    
    def create_zip(self, session_id: str) -> str:
        """
        Create zip of all generated files
        
        Returns:
            Path to zip file
        """
        pass
```

---

## Frontend Backend API

### REST Endpoints

#### POST /api/chat
Start a new chat session.

**Request:**
```json
{
  "requirement": "Build a REST API for task management"
}
```

**Request Model:** `SessionRequest`

**Response:**
```json
{
  "session_id": "uuid-string",
  "state": {
    "requirement": "Build a REST API for task management",
    "active_phase": "requirements",
    "needs_clarification": false
  },
  "first_message": {
    "agent": "pm",
    "content": "I understand you want a REST API...",
    "timestamp": "2026-01-01T12:00:00Z"
  }
}
```

#### GET /api/state/{session_id}
Get current state of a session.

**Response:**
```json
{
  "session_id": "uuid-string",
  "requirement": "...",
  "prd": "...",
  "architecture": "...",
  "code_files": {"src/main.py": "..."},
  "tests": {"tests/test_main.py": "..."},
  "conversation": [...],
  "active_phase": "implementation",
  "needs_clarification": false
}
```

#### POST /api/message
Send a message to continue conversation.

**Request:**
```json
{
  "session_id": "uuid-string",
  "message": "Yes, I want full CRUD operations"
}
```

**Response:**
```json
{
  "action": {
    "thought": "...",
    "action": "produce_prd",
    "content": "...",
    "target_agent": "manager"
  }
}
```

#### GET /api/files/{session_id}
Get all generated files.

**Response:**
```json
{
  "files": [
    {
      "path": "prd.md",
      "content": "...",
      "type": "document"
    },
    {
      "path": "src/main.py",
      "content": "...",
      "type": "code"
    }
  ]
}
```

#### GET /api/files/{session_id}/download
Download all files as zip.

**Response:** ZIP file

### WebSocket Endpoint

#### /ws/chat
Real-time chat connection.

**Connection URL:** `ws://localhost:8000/ws/chat?session_id=uuid-string`

**Client → Server Messages:**
```json
{
  "type": "message",
  "data": {
    "message": "User input"
  }
}
```

**Server → Client Messages:**

1. Agent Message:
```json
{
  "type": "message",
  "data": {
    "agent": "pm",
    "content": "Agent response",
    "timestamp": "2026-01-01T12:00:00Z"
  }
}
```

2. Agent Action:
```json
{
  "type": "agent_action",
  "data": {
    "action": "produce_prd",
    "target_agent": "manager",
    "content": "...",
    "file_updates": {}
  }
}
```

3. State Update:
```json
{
  "type": "state_update",
  "data": {
    "active_phase": "architecture",
    "prd": "..."
  }
}
```

4. File Update:
```json
{
  "type": "file_update",
  "data": {
    "filepath": "prd.md",
    "content": "..."
  }
}
```

5. Complete:
```json
{
  "type": "complete",
  "data": {
    "session_id": "uuid-string"
  }
}
```

6. Error:
```json
{
  "type": "error",
  "data": {
    "message": "Error description"
  }
}
```

---

## File Output Specification

### File Storage Strategy

The system uses a two-tier file storage approach:
1. **In-Memory Storage**: During agent conversations, files (code, tests, PRD, architecture) are stored in-memory in `ProjectState.code_files` and `ProjectState.tests`
2. **Disk Persistence**: The API layer uses `FileWriter` to persist files to disk when requested via REST endpoints or WebSocket

This separation allows for fast in-memory operations during agent collaboration while providing persistent file storage for user download.

### Output Directory Structure

```
output/{session_id}/
├── PRD.md                          # Product Requirements Document
├── ARCHITECTURE.md                 # System Architecture
├── src/
│   ├── __init__.py
│   ├── main.py                     # Main entry point
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── business_logic.py
│   └── utils/
│       ├── __init__.py
│       └── helpers.py
└── tests/
    ├── __init__.py
    ├── conftest.py                 # Pytest fixtures
    ├── test_main.py
    └── test_business_logic.py
```

### PRD Template

```markdown
# Product Requirements Document

## Overview
[Brief description of the project]

## Objectives
- [ ] Objective 1
- [ ] Objective 2

## Features
### Feature 1: [Feature Name]
- Description
- Acceptance Criteria
  - [ ] Criteria 1
  - [ ] Criteria 2

## Constraints
- Technical constraints
- Time/resource constraints

## Success Criteria
- [ ] Metric 1
- [ ] Metric 2
```

### Architecture Template

```markdown
# System Architecture

## Overview
[High-level system description]

## Components
### [Component Name]
- Responsibility
- Dependencies
- Interfaces

## Data Flow
[Diagram or description of data flow]

## Technology Choices
- Python version
- Key libraries
- Frameworks

## File Structure
```
src/
├── main.py
├── config/
├── core/
└── utils/
```
```

### Code Standards

**Main Entry Point (main.py):**
```python
"""Main application entry point."""

from typing import Optional
from config.settings import Settings
from core.business_logic import BusinessLogic


def main() -> None:
    """Main function."""
    settings = Settings()
    logic = BusinessLogic(settings)
    # Application logic here


if __name__ == "__main__":
    main()
```

**Module Template:**
```python
"""Module description."""

from typing import List, Dict


class ClassName:
    """Class description."""
    
    def __init__(self, param: str) -> None:
        """Initialize ClassName.
        
        Args:
            param: Description of parameter
        """
        self.param = param
    
    def method_name(self, input: str) -> str:
        """Method description.
        
        Args:
            input: Input description
        
        Returns:
            Output description
        """
        return input.upper()
```

### Test Template

**conftest.py:**
```python
"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def sample_data():
    """Sample data fixture."""
    return {"key": "value"}
```

**test_main.py:**
```python
"""Tests for main module."""

import pytest
from main import main


def test_main_runs():
    """Test that main runs without errors."""
    main()  # Should not raise exception
```

---

## Error Handling

### Exception Hierarchy

```python
class AgentError(Exception):
    """Base exception for agent errors"""
    pass

class LLMError(AgentError):
    """LLM client errors"""
    pass

class StateError(AgentError):
    """State management errors"""
    pass

class RoutingError(AgentError):
    """Routing errors"""
    pass

class ValidationError(AgentError):
    """Validation errors"""
    pass
```

### Error Response Format

```json
{
  "type": "error",
  "data": {
    "error_type": "LLMError",
    "message": "Failed to get LLM response",
    "details": {
      "agent": "pm",
      "session_id": "uuid-string"
    }
  },
  "timestamp": "2026-01-01T12:00:00Z"
}
```

### Error Handling Strategy

1. **LLM Errors**: Retry with exponential backoff (max 3 retries)
2. **State Errors**: Log and return user-friendly message
3. **Routing Errors**: Default to manager for review
4. **Validation Errors**: Return specific validation messages

---

## Appendix

### Agent Color Codes
- PM: 🔵 Blue (#3B82F6)
- Manager: 🟢 Green (#10B981)
- Engineer: 🟠 Orange (#F59E0B)
- Tester: 🟣 Purple (#8B5CF6)

### Token Estimation
- Approximate: 1 token ≈ 4 characters
- Base agent context: ~2000 tokens
- System prompt: ~500 tokens
- Relevant state: ~800 tokens
- Recent messages: ~700 tokens

### Model Parameters
- Temperature: 0.7 (balanced creativity)
- Max tokens: 2000 (compact responses)
- Top-p: 0.9

---

**Document Version:** 1.0  
**Last Updated:** 2026-01-01  
**Status:** Complete
