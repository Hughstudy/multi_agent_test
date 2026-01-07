"""Centralized retry management with configurable strategies."""

import asyncio
import logging
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Callable, TypeVar, Optional, Any, Tuple

from src.core.exceptions import LLMError

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryStrategy(Enum):
    """Retry strategy types."""

    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIXED_DELAY = "fixed_delay"
    IMMEDIATE = "immediate"


class ErrorClassification(Enum):
    """Error classification for retry decisions."""

    RETRYABLE = "retryable"  # Transient errors (timeouts, rate limits)
    NON_RETRYABLE = "non_retryable"  # Permanent errors (validation, auth)
    CRITICAL = "critical"  # System errors (state corruption, config)


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_retries: int = 3
    initial_delay: float = 1.0
    max_delay: float = 60.0
    backoff_multiplier: float = 2.0
    jitter: bool = True
    jitter_range: float = 0.1
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF


@dataclass
class RetryResult:
    """Result of a retry attempt."""

    success: bool
    attempts: int
    total_delay: float
    result: Any = None
    error: Optional[Exception] = None
    error_classification: Optional[ErrorClassification] = None


class RetryPolicy(ABC):
    """Base class for retry policies."""

    @abstractmethod
    def should_retry(
        self, attempt: int, error: Exception, config: RetryConfig
    ) -> Tuple[bool, Optional[float]]:
        """
        Determine if operation should be retried.

        Args:
            attempt: Current attempt number (1-indexed)
            error: Exception that occurred
            config: Retry configuration

        Returns:
            Tuple of (should_retry, delay_before_retry)
        """
        pass

    @abstractmethod
    def classify_error(self, error: Exception) -> ErrorClassification:
        """Classify error for retry decisions."""
        pass


class DefaultRetryPolicy(RetryPolicy):
    """Default retry policy with exponential backoff."""

    # Error types that are retryable
    RETRYABLE_ERRORS = (
        asyncio.TimeoutError,
        TimeoutError,
    )

    # Error patterns that indicate retryable issues
    RETRYABLE_PATTERNS = (
        "timeout",
        "rate limit",
        "temporary",
        "unavailable",
        "connection",
        "network",
    )

    def __init__(self) -> None:
        self._failure_counts: dict[str, int] = {}

    def should_retry(
        self, attempt: int, error: Exception, config: RetryConfig
    ) -> Tuple[bool, Optional[float]]:
        """Determine if operation should be retry."""
        if attempt >= config.max_retries:
            return False, None

        classification = self.classify_error(error)

        if classification == ErrorClassification.CRITICAL:
            return False, None

        if classification == ErrorClassification.NON_RETRYABLE:
            return False, None

        # Calculate delay based on strategy
        delay = self._calculate_delay(attempt, config)
        return True, delay

    def classify_error(self, error: Exception) -> ErrorClassification:
        """Classify error for retry decisions."""
        error_msg = str(error).lower()

        # Check for critical errors
        if isinstance(error, (MemoryError, SystemError)):
            return ErrorClassification.CRITICAL

        # Check for LLM-specific errors
        if isinstance(error, LLMError):
            # LLM errors are retryable by default
            return ErrorClassification.RETRYABLE

        # Check for known retryable error types
        if isinstance(error, self.RETRYABLE_ERRORS):
            return ErrorClassification.RETRYABLE

        # Check error message for retryable patterns
        for pattern in self.RETRYABLE_PATTERNS:
            if pattern in error_msg:
                return ErrorClassification.RETRYABLE

        # Default to non-retryable for unknown errors
        return ErrorClassification.NON_RETRYABLE

    def _calculate_delay(self, attempt: int, config: RetryConfig) -> float:
        """Calculate delay before next retry."""
        if config.strategy == RetryStrategy.IMMEDIATE:
            return 0

        if config.strategy == RetryStrategy.FIXED_DELAY:
            delay = config.initial_delay
        elif config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = config.initial_delay * attempt
        else:  # EXPONENTIAL_BACKOFF
            delay = config.initial_delay * (config.backoff_multiplier ** (attempt - 1))

        # Cap at max delay
        delay = min(delay, config.max_delay)

        # Add jitter if enabled
        if config.jitter:
            jitter_amount = delay * config.jitter_range
            delay += random.uniform(-jitter_amount, jitter_amount)

        return max(0, delay)


class CircuitBreaker:
    """Circuit breaker pattern for preventing cascading failures."""

    def __init__(
        self,
        failure_threshold: int = 5,
        success_threshold: int = 2,
        timeout: timedelta = timedelta(seconds=60),
    ):
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            success_threshold: Number of successes needed to close circuit
            timeout: Time to wait before attempting to close circuit
        """
        self.failure_threshold = failure_threshold
        self.success_threshold = success_threshold
        self.timeout = timeout
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[datetime] = None
        self._state = "closed"  # closed, open, half_open

    def is_open(self) -> bool:
        """Check if circuit is open (blocking requests)."""
        if self._state == "open":
            # Check if we should attempt to close
            if self._last_failure_time:
                time_since_failure = datetime.now(timezone.utc) - self._last_failure_time
                if time_since_failure >= self.timeout:
                    logger.info("Circuit breaker timeout elapsed, entering half-open state")
                    self._state = "half_open"
                    return False
            return True
        return False

    def record_success(self):
        """Record a successful operation."""
        if self._state == "half_open":
            self._success_count += 1
            if self._success_count >= self.success_threshold:
                logger.info("Circuit breaker closing after successful recovery")
                self._state = "closed"
                self._failure_count = 0
                self._success_count = 0
        elif self._state == "closed":
            self._failure_count = max(0, self._failure_count - 1)

    def record_failure(self):
        """Record a failed operation."""
        self._failure_count += 1
        self._last_failure_time = datetime.now(timezone.utc)

        if self._failure_count >= self.failure_threshold:
            logger.warning(f"Circuit breaker opening after {self._failure_count} failures")
            self._state = "open"


class RetryManager:
    """Centralized retry management with configurable strategies."""

    _default_config = RetryConfig()
    _default_policy = DefaultRetryPolicy()
    _circuit_breakers: dict[str, CircuitBreaker] = {}

    @classmethod
    def configure(
        cls,
        max_retries: Optional[int] = None,
        initial_delay: Optional[float] = None,
        strategy: Optional[RetryStrategy] = None,
    ) -> None:
        """
        Configure default retry behavior.

        Args:
            max_retries: Maximum number of retry attempts
            initial_delay: Initial delay before first retry
            strategy: Retry strategy to use
        """
        if max_retries is not None:
            cls._default_config.max_retries = max_retries
        if initial_delay is not None:
            cls._default_config.initial_delay = initial_delay
        if strategy is not None:
            cls._default_config.strategy = strategy

    @classmethod
    async def execute(
        cls,
        operation: Callable[..., Any],
        *args: Any,
        config: Optional[RetryConfig] = None,
        policy: Optional[RetryPolicy] = None,
        circuit_breaker_key: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        """
        Execute operation with retry logic.

        Args:
            operation: Async operation to execute
            *args: Positional arguments for operation
            config: Retry configuration (uses default if None)
            policy: Retry policy (uses default if None)
            circuit_breaker_key: Key for circuit breaker (optional)
            **kwargs: Keyword arguments for operation

        Returns:
            Result of successful operation

        Raises:
            Exception: Last exception if all retries exhausted
        """
        config = config or cls._default_config
        policy = policy or cls._default_policy

        # Check circuit breaker
        if circuit_breaker_key:
            cb = cls._get_circuit_breaker(circuit_breaker_key)
            if cb.is_open():
                raise LLMError(
                    "Circuit breaker is open, request blocked",
                    agent="system",
                )

        attempt = 0
        total_delay = 0.0
        last_error: Optional[Exception] = None

        while attempt < config.max_retries:
            attempt += 1

            try:
                result = await operation(*args, **kwargs)

                # Record success
                if circuit_breaker_key:
                    cb = cls._get_circuit_breaker(circuit_breaker_key)
                    cb.record_success()

                logger.debug(f"Operation succeeded on attempt {attempt}/{config.max_retries}")
                return result

            except Exception as e:
                last_error = e
                classification = policy.classify_error(e)

                # Record failure for circuit breaker
                if circuit_breaker_key:
                    cb = cls._get_circuit_breaker(circuit_breaker_key)
                    cb.record_failure()

                should_retry, delay = policy.should_retry(attempt, e, config)

                if not should_retry:
                    logger.error(
                        f"Operation failed on attempt {attempt}/{config.max_retries}. "
                        f"Error classification: {classification.value}. Not retrying."
                    )
                    raise

                # Delay is guaranteed to be float when should_retry is True
                if delay is None:
                    delay = config.initial_delay

                logger.warning(
                    f"Operation failed on attempt {attempt}/{config.max_retries}. "
                    f"Retrying in {delay:.2f}s. Error: {str(e)[:100]}"
                )

                total_delay += delay
                await asyncio.sleep(delay)

        # All retries exhausted
        error_msg = (
            f"Operation failed after {attempt} attempts. "
            f"Total delay: {total_delay:.2f}s. Last error: {str(last_error)}"
        )
        logger.error(error_msg)

        raise LLMError(
            error_msg,
            agent="system",
            attempt=attempt,
        ) from last_error

    @classmethod
    def _get_circuit_breaker(cls, key: str) -> CircuitBreaker:
        """Get or create circuit breaker for key."""
        if key not in cls._circuit_breakers:
            cls._circuit_breakers[key] = CircuitBreaker()
        return cls._circuit_breakers[key]

    @classmethod
    def reset_circuit_breaker(cls, key: str) -> None:
        """Reset circuit breaker for key."""
        if key in cls._circuit_breakers:
            del cls._circuit_breakers[key]

    @classmethod
    def get_circuit_breaker_state(cls, key: str) -> Optional[str]:
        """Get current state of circuit breaker."""
        if key in cls._circuit_breakers:
            return cls._circuit_breakers[key]._state
        return None
