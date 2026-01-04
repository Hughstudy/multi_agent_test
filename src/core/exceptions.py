"""Custom exceptions for the application."""


class AgentError(Exception):
    """Base exception for agent errors."""


class LLMError(AgentError):
    """LLM client errors."""

    def __init__(self, message: str, agent: str = "") -> None:
        super().__init__(message)
        self.agent = agent


class StateError(AgentError):
    """State management errors."""

    def __init__(self, message: str, session_id: str = "") -> None:
        super().__init__(message)
        self.session_id = session_id


class RoutingError(AgentError):
    """Routing errors."""

    def __init__(self, message: str, current_agent: str = "") -> None:
        super().__init__(message)
        self.current_agent = current_agent


class ValidationError(AgentError):
    """Validation errors."""

    def __init__(self, message: str, field: str = "") -> None:
        super().__init__(message)
        self.field = field
