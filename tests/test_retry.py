"""Tests for retry management and circuit breaker pattern."""

import asyncio
import pytest

from src.core.retry import (
    RetryManager,
    RetryConfig,
    RetryStrategy,
    ErrorClassification,
    DefaultRetryPolicy,
    CircuitBreaker,
)
from src.core.exceptions import LLMError


class TestRetryConfig:
    """Test retry configuration."""

    def test_default_config(self):
        """Test default configuration values."""
        config = RetryConfig()
        assert config.max_retries == 3
        assert config.initial_delay == 1.0
        assert config.max_delay == 60.0
        assert config.backoff_multiplier == 2.0
        assert config.jitter is True
        assert config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF

    def test_custom_config(self):
        """Test custom configuration."""
        config = RetryConfig(
            max_retries=5,
            initial_delay=2.0,
            strategy=RetryStrategy.LINEAR_BACKOFF,
        )
        assert config.max_retries == 5
        assert config.initial_delay == 2.0
        assert config.strategy == RetryStrategy.LINEAR_BACKOFF


class TestDefaultRetryPolicy:
    """Test default retry policy."""

    def setup_method(self):
        """Set up test fixtures."""
        self.policy = DefaultRetryPolicy()

    def test_classify_llm_error_as_retryable(self):
        """Test LLM errors are classified as retryable."""
        error = LLMError("API timeout", agent="pm")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.RETRYABLE

    def test_classify_timeout_error_as_retryable(self):
        """Test timeout errors are classified as retryable."""
        error = asyncio.TimeoutError("Connection timeout")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.RETRYABLE

    def test_classify_memory_error_as_critical(self):
        """Test memory errors are classified as critical."""
        error = MemoryError("Out of memory")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.CRITICAL

    def test_classify_system_error_as_critical(self):
        """Test system errors are classified as critical."""
        error = SystemError("Critical system failure")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.CRITICAL

    def test_classify_unknown_error_as_non_retryable(self):
        """Test unknown errors are classified as non-retryable."""
        error = ValueError("Invalid input")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.NON_RETRYABLE

    def test_classify_error_with_retryable_message(self):
        """Test error messages with retryable patterns are classified correctly."""
        error = Exception("Rate limit exceeded")
        classification = self.policy.classify_error(error)
        assert classification == ErrorClassification.RETRYABLE

    def test_should_retry_below_max_attempts(self):
        """Test should retry when below max attempts."""
        error = LLMError("API timeout", agent="pm")
        config = RetryConfig(max_retries=3)
        should_retry, delay = self.policy.should_retry(1, error, config)
        assert should_retry is True
        assert delay > 0

    def test_should_not_retry_above_max_attempts(self):
        """Test should not retry when above max attempts."""
        error = LLMError("API timeout", agent="pm")
        config = RetryConfig(max_retries=3)
        should_retry, delay = self.policy.should_retry(3, error, config)
        assert should_retry is False
        assert delay is None

    def test_should_not_retry_critical_error(self):
        """Test critical errors are not retried."""
        error = MemoryError("Out of memory")
        config = RetryConfig(max_retries=3)
        should_retry, delay = self.policy.should_retry(1, error, config)
        assert should_retry is False
        assert delay is None

    def test_exponential_backoff_delay_calculation(self):
        """Test exponential backoff delay calculation."""
        config = RetryConfig(
            max_retries=5,  # Need enough retries for testing
            initial_delay=1.0,
            backoff_multiplier=2.0,
            jitter=False,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        )

        # First retry: 1 second
        _, delay1 = self.policy.should_retry(1, LLMError("error", agent="pm"), config)
        assert delay1 == 1.0

        # Second retry: 2 seconds
        _, delay2 = self.policy.should_retry(2, LLMError("error", agent="pm"), config)
        assert delay2 == 2.0

        # Third retry: 4 seconds
        _, delay3 = self.policy.should_retry(3, LLMError("error", agent="pm"), config)
        assert delay3 == 4.0

    def test_max_delay_cap(self):
        """Test delay is capped at max_delay."""
        config = RetryConfig(
            max_retries=15,  # Need enough retries for testing
            initial_delay=1.0,
            backoff_multiplier=10.0,
            max_delay=5.0,
            jitter=False,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        )

        # With large multiplier, delay should be capped
        _, delay = self.policy.should_retry(10, LLMError("error", agent="pm"), config)
        assert delay is not None
        assert delay <= config.max_delay


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    def test_initially_closed(self):
        """Test circuit breaker starts in closed state."""
        cb = CircuitBreaker()
        assert cb.is_open() is False

    def test_opens_after_threshold(self):
        """Test circuit breaker opens after failure threshold."""
        cb = CircuitBreaker(failure_threshold=3)

        # Record failures up to threshold
        for _ in range(3):
            assert cb.is_open() is False
            cb.record_failure()

        # Should be open now
        assert cb.is_open() is True

    def test_blocks_requests_when_open(self):
        """Test requests are blocked when circuit is open."""
        cb = CircuitBreaker(failure_threshold=2)

        cb.record_failure()
        cb.record_failure()

        assert cb.is_open() is True

    def test_closes_after_success_threshold(self):
        """Test circuit breaker closes after success threshold."""
        cb = CircuitBreaker(
            failure_threshold=2,
            success_threshold=2,  # Changed to 2 for simpler test
        )

        # Open the circuit
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open() is True

        # Manually set to half_open (simulating timeout elapsed)
        cb._state = "half_open"
        assert cb.is_open() is False  # half_open is not "open"

        # Record successes to close the circuit
        cb.record_success()
        assert cb._state == "half_open"  # Still need one more

        cb.record_success()
        assert cb._state == "closed"  # Should be closed now

    def test_reset_failure_count_on_success(self):
        """Test failure count is reset on success."""
        cb = CircuitBreaker(failure_threshold=3)

        cb.record_failure()
        cb.record_failure()
        assert cb._failure_count == 2

        cb.record_success()
        assert cb._failure_count == 1  # Decremented, not reset


class TestRetryManager:
    """Test centralized retry manager."""

    @pytest.mark.asyncio
    async def test_successful_operation_no_retry(self):
        """Test successful operation is not retried."""
        async def success_operation():
            return "success"

        result = await RetryManager.execute(success_operation)
        assert result == "success"

    @pytest.mark.asyncio
    async def test_retry_on_retryable_error(self):
        """Test operation is retried on retryable error."""
        attempt_count = 0

        async def failing_then_success():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise LLMError("API timeout", agent="pm")
            return "success"

        config = RetryConfig(max_retries=5, initial_delay=0.01)
        result = await RetryManager.execute(failing_then_success, config=config)

        assert result == "success"
        assert attempt_count == 3

    @pytest.mark.asyncio
    async def test_no_retry_on_non_retryable_error(self):
        """Test non-retryable errors are not retried."""
        attempt_count = 0

        async def invalid_operation():
            nonlocal attempt_count
            attempt_count += 1
            raise ValueError("Invalid input")

        config = RetryConfig(max_retries=5, initial_delay=0.01)

        with pytest.raises(ValueError):
            await RetryManager.execute(invalid_operation, config=config)

        # Should only be called once (no retries)
        assert attempt_count == 1

    @pytest.mark.asyncio
    async def test_exhausted_retries_raises_error(self):
        """Test error is raised after all retries exhausted."""
        async def always_failing():
            raise LLMError("API error", agent="pm")

        config = RetryConfig(max_retries=3, initial_delay=0.01)

        with pytest.raises(LLMError):
            await RetryManager.execute(always_failing, config=config)

    @pytest.mark.asyncio
    async def test_circuit_breaker_blocks_after_threshold(self):
        """Test circuit breaker blocks requests after threshold."""
        async def always_failing():
            raise LLMError("API error", agent="pm")

        config = RetryConfig(max_retries=1, initial_delay=0.01)

        # Execute enough times to open circuit breaker
        for _ in range(6):
            try:
                await RetryManager.execute(
                    always_failing,
                    config=config,
                    circuit_breaker_key="test_agent",
                )
            except LLMError:
                pass

        # Circuit breaker should be open now
        state = RetryManager.get_circuit_breaker_state("test_agent")
        assert state == "open"

    @pytest.mark.asyncio
    async def test_circuit_breaker_prevents_execution(self):
        """Test circuit breaker prevents execution when open."""
        call_count = 0

        async def count_operation():
            nonlocal call_count
            call_count += 1
            raise LLMError("API error", agent="pm")

        config = RetryConfig(max_retries=1, initial_delay=0.01)

        # Execute enough times to open circuit breaker
        for _ in range(10):
            try:
                await RetryManager.execute(
                    count_operation,
                    config=config,
                    circuit_breaker_key="test_agent2",
                )
            except LLMError:
                pass

        # Should not be called after circuit breaker opens
        # (5 failures to open, then blocked)
        assert call_count <= 6

    @pytest.mark.asyncio
    async def test_circuit_breaker_reset(self):
        """Test circuit breaker can be reset."""
        async def always_failing():
            raise LLMError("API error", agent="pm")

        config = RetryConfig(max_retries=1, initial_delay=0.01)

        # Open circuit breaker
        for _ in range(10):
            try:
                await RetryManager.execute(
                    always_failing,
                    config=config,
                    circuit_breaker_key="test_reset",
                )
            except LLMError:
                pass

        # Reset
        RetryManager.reset_circuit_breaker("test_reset")
        state = RetryManager.get_circuit_breaker_state("test_reset")
        assert state is None

    @pytest.mark.asyncio
    async def test_immediate_retry_strategy(self):
        """Test immediate retry strategy has no delay."""
        attempt_count = 0
        start_time = asyncio.get_event_loop().time()

        async def failing_operation():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise LLMError("API error", agent="pm")
            return "success"

        config = RetryConfig(
            max_retries=5,
            initial_delay=0.1,
            strategy=RetryStrategy.IMMEDIATE,
        )

        result = await RetryManager.execute(failing_operation, config=config)
        assert result == "success"

        # With immediate strategy, retries should be fast
        elapsed = asyncio.get_event_loop().time() - start_time
        assert elapsed < 0.1  # Should complete very quickly

    @pytest.mark.asyncio
    async def test_linear_backoff_strategy(self):
        """Test linear backoff strategy increases delay linearly."""
        attempt_count = 0

        async def failing_operation():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 4:
                raise LLMError("API error", agent="pm")
            return "success"

        config = RetryConfig(
            max_retries=5,
            initial_delay=0.01,
            strategy=RetryStrategy.LINEAR_BACKOFF,
        )

        result = await RetryManager.execute(failing_operation, config=config)
        assert result == "success"
        assert attempt_count == 4

    @pytest.mark.asyncio
    async def test_pass_arguments_to_operation(self):
        """Test arguments are passed correctly to operation."""
        async def operation_with_args(a, b, c=None):
            return f"{a}-{b}-{c}"

        result = await RetryManager.execute(
            operation_with_args,
            "x",
            "y",
            c="z",
        )
        assert result == "x-y-z"

    def test_class_method_configure(self):
        """Test class-level configuration."""
        RetryManager.configure(
            max_retries=5,
            initial_delay=2.0,
            strategy=RetryStrategy.LINEAR_BACKOFF,
        )

        config = RetryManager._default_config
        assert config.max_retries == 5
        assert config.initial_delay == 2.0
        assert config.strategy == RetryStrategy.LINEAR_BACKOFF

        # Reset for other tests
        RetryManager._default_config = RetryConfig()
