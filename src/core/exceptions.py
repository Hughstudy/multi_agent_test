"""Custom exceptions for the application."""


class AgentError(Exception):
    """Base exception for agent errors."""


class LLMError(AgentError):
    """LLM client errors."""

    def __init__(self, message: str, agent: str = "", attempt: int = 0) -> None:
        super().__init__(message)
        self.agent = agent
        self.attempt = attempt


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


class RetryableError(AgentError):
    """Errors that can be retried."""

    def __init__(self, message: str, attempt: int = 0, max_attempts: int = 3) -> None:
        super().__init__(message)
        self.attempt = attempt
        self.max_attempts = max_attempts


class HandoffError(AgentError):
    """Errors during agent handoff."""

    def __init__(self, message: str, from_agent: str = "", to_agent: str = "") -> None:
        super().__init__(message)
        self.from_agent = from_agent
        self.to_agent = to_agent


class SessionExpiredError(AgentError):
    """Session has expired."""

    def __init__(self, message: str, session_id: str = "") -> None:
        super().__init__(message)
        self.session_id = session_id
