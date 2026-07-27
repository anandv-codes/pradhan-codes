"""
Phase 4b: Resilience Layer

Implements retry logic, circuit breaker pattern, timeout enforcement, and failure classification.

TODO Phase 4b Implementation Checklist:
  - [x] RetryEngine with exponential backoff + jitter
  - [x] CircuitBreaker 3-state machine (CLOSED, OPEN, HALF_OPEN)
  - [x] TimeoutEnforcer with asyncio.wait_for
  - [x] FailureClassifier (RECOVERABLE vs PERMANENT)
  - [ ] Integration tests simulating cascading failures
  - [ ] Structured logging on all resilience operations
  - [ ] Performance benchmarks (backoff timing accuracy)
  - [ ] Circuit breaker state recovery metrics
  - [ ] Timeout enforcement edge cases (concurrent calls)
  - [ ] Integration with ToolRegistry in Phase 4c
"""

import asyncio
import random
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any, Callable, Generic, Optional, TypeVar

import structlog

from mentor.application.tools.errors import (
    CircuitBreakerOpenError,
    ToolConnectionError,
    ToolError,
    ToolPermissionError,
    ToolTimeoutError,
    ToolValidationError,
)

logger = structlog.get_logger(__name__)

T = TypeVar("T")


class CircuitBreakerState(Enum):
    """State machine for circuit breaker pattern."""

    CLOSED = "closed"  # Normal operation, accepting requests
    OPEN = "open"  # Failing fast, rejecting all requests
    HALF_OPEN = "half_open"  # Testing recovery, allowing limited requests


class FailureRecoverability(Enum):
    """Classification of tool errors by recoverability."""

    RECOVERABLE = "recoverable"  # Transient (timeout, network) → retry
    PERMANENT = "permanent"  # Persistent (permission, validation) → fail fast
    CIRCUIT_OPEN = "circuit_open"  # Tool known to be down → fail immediately


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """Configuration for circuit breaker behavior."""

    failure_threshold: int = 5  # Failures before opening circuit
    success_threshold: int = 2  # Successes in HALF_OPEN to close circuit
    timeout_seconds: int = 60  # Time before OPEN→HALF_OPEN transition
    half_open_max_requests: int = 1  # Max requests allowed in HALF_OPEN


@dataclass
class CircuitBreakerMetrics:
    """Metrics tracked by circuit breaker."""

    total_calls: int = 0
    total_failures: int = 0
    total_successes: int = 0
    last_failure_time: Optional[datetime] = None
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    half_open_requests: int = 0
    state_changes: list[tuple[datetime, CircuitBreakerState]] = field(
        default_factory=list
    )


class CircuitBreaker:
    """
    Circuit breaker pattern implementation.

    State transitions:
      CLOSED (normal) → OPEN (too many failures) → HALF_OPEN (testing) → CLOSED
    """

    def __init__(
        self,
        tool_id: str,
        config: CircuitBreakerConfig = CircuitBreakerConfig(),
    ):
        self.tool_id = tool_id
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.metrics = CircuitBreakerMetrics()

    def is_open(self) -> bool:
        """Check if circuit is open (rejecting requests)."""
        if self.state == CircuitBreakerState.OPEN:
            # Check if timeout has elapsed to transition to HALF_OPEN
            if self.metrics.last_failure_time is None:
                return True

            elapsed = datetime.now(UTC) - self.metrics.last_failure_time
            if elapsed >= timedelta(seconds=self.config.timeout_seconds):
                logger.info(
                    "circuit_breaker.half_open_transition",
                    tool_id=self.tool_id,
                    elapsed_seconds=elapsed.total_seconds(),
                )
                self._transition_to(CircuitBreakerState.HALF_OPEN)
                return False

            return True

        return False

    def record_success(self) -> None:
        """Record a successful tool invocation."""
        self.metrics.total_calls += 1
        self.metrics.total_successes += 1
        self.metrics.consecutive_successes += 1
        self.metrics.consecutive_failures = 0

        logger.debug(
            "circuit_breaker.success",
            tool_id=self.tool_id,
            state=self.state.value,
            consecutive_successes=self.metrics.consecutive_successes,
        )

        # HALF_OPEN → CLOSED when threshold reached
        if (
            self.state == CircuitBreakerState.HALF_OPEN
            and self.metrics.consecutive_successes >= self.config.success_threshold
        ):
            logger.info(
                "circuit_breaker.closed",
                tool_id=self.tool_id,
                successes_in_half_open=self.metrics.consecutive_successes,
            )
            self._transition_to(CircuitBreakerState.CLOSED)
            self.metrics.consecutive_failures = 0

    def record_failure(self, error: Exception) -> None:
        """Record a failed tool invocation."""
        self.metrics.total_calls += 1
        self.metrics.total_failures += 1
        self.metrics.consecutive_failures += 1
        self.metrics.consecutive_successes = 0
        self.metrics.last_failure_time = datetime.now(UTC)

        logger.debug(
            "circuit_breaker.failure",
            tool_id=self.tool_id,
            state=self.state.value,
            consecutive_failures=self.metrics.consecutive_failures,
            error=str(error),
        )

        # CLOSED → OPEN when threshold reached
        if (
            self.state == CircuitBreakerState.CLOSED
            and self.metrics.consecutive_failures >= self.config.failure_threshold
        ):
            logger.warning(
                "circuit_breaker.open",
                tool_id=self.tool_id,
                failure_count=self.metrics.consecutive_failures,
                threshold=self.config.failure_threshold,
            )
            self._transition_to(CircuitBreakerState.OPEN)

        # HALF_OPEN → OPEN immediately on failure
        elif self.state == CircuitBreakerState.HALF_OPEN:
            logger.warning(
                "circuit_breaker.reopened",
                tool_id=self.tool_id,
                reason="failure_in_half_open",
            )
            self._transition_to(CircuitBreakerState.OPEN)
            self.metrics.consecutive_failures = 1
            self.metrics.consecutive_successes = 0

    def _transition_to(self, new_state: CircuitBreakerState) -> None:
        """Transition to new state and record transition."""
        old_state = self.state
        self.state = new_state
        self.metrics.state_changes.append((datetime.now(UTC), new_state))

        logger.info(
            "circuit_breaker.state_transition",
            tool_id=self.tool_id,
            from_state=old_state.value,
            to_state=new_state.value,
        )

    def reset(self) -> None:
        """Reset circuit breaker to CLOSED (for testing)."""
        logger.debug("circuit_breaker.reset", tool_id=self.tool_id)
        self.state = CircuitBreakerState.CLOSED
        self.metrics = CircuitBreakerMetrics()


@dataclass
class RetryPolicy:
    """Configuration for retry behavior with exponential backoff."""

    max_attempts: int = 3
    initial_delay_ms: int = 100
    max_delay_ms: int = 30000  # 30 seconds
    backoff_multiplier: float = 2.0
    jitter_factor: float = 0.2  # ±20% randomization

    def validate(self) -> None:
        """Validate retry policy configuration."""
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.initial_delay_ms < 0:
            raise ValueError("initial_delay_ms must be >= 0")
        if self.max_delay_ms < self.initial_delay_ms:
            raise ValueError("max_delay_ms must be >= initial_delay_ms")
        if self.backoff_multiplier < 1.0:
            raise ValueError("backoff_multiplier must be >= 1.0")
        if not 0 <= self.jitter_factor <= 1.0:
            raise ValueError("jitter_factor must be between 0 and 1")


class RetryEngine:
    """Exponential backoff with jitter for resilient retries."""

    def __init__(self, policy: RetryPolicy):
        policy.validate()
        self.policy = policy

    def calculate_delay_ms(self, attempt: int) -> int:
        """
        Calculate delay for given attempt number (0-indexed).

        Formula: delay = min(initial * (multiplier ^ attempt), max) * jitter
        """
        if attempt < 0:
            raise ValueError("attempt must be >= 0")

        # Base exponential delay
        base_delay = self.policy.initial_delay_ms * (
            self.policy.backoff_multiplier ** attempt
        )
        capped_delay = min(base_delay, self.policy.max_delay_ms)

        # Apply jitter: ±jitter_factor%
        jitter_min = capped_delay * (1 - self.policy.jitter_factor)
        jitter_max = capped_delay * (1 + self.policy.jitter_factor)
        final_delay = random.uniform(jitter_min, jitter_max)

        return int(final_delay)

    async def execute_with_retry(
        self,
        func: Callable[..., Any],
        *args,
        tool_id: str = "unknown",
        **kwargs,
    ) -> Any:
        """
        Execute function with exponential backoff retry logic.

        Raises the last exception if all attempts fail.
        """
        last_exception: Optional[Exception] = None

        for attempt in range(self.policy.max_attempts):
            try:
                logger.debug(
                    "retry.attempt",
                    tool_id=tool_id,
                    attempt=attempt + 1,
                    max_attempts=self.policy.max_attempts,
                )

                # Execute function
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)

                logger.debug(
                    "retry.success",
                    tool_id=tool_id,
                    attempt=attempt + 1,
                )
                return result

            except Exception as e:
                last_exception = e
                logger.debug(
                    "retry.failure",
                    tool_id=tool_id,
                    attempt=attempt + 1,
                    error=str(e),
                    error_type=type(e).__name__,
                )

                # Don't retry if last attempt
                if attempt >= self.policy.max_attempts - 1:
                    break

                # Calculate delay and wait
                delay_ms = self.calculate_delay_ms(attempt)
                delay_seconds = delay_ms / 1000.0

                logger.debug(
                    "retry.backoff",
                    tool_id=tool_id,
                    attempt=attempt + 1,
                    delay_ms=delay_ms,
                )

                await asyncio.sleep(delay_seconds)

        # All attempts exhausted
        logger.warning(
            "retry.exhausted",
            tool_id=tool_id,
            max_attempts=self.policy.max_attempts,
            last_error=str(last_exception),
        )
        raise last_exception or RuntimeError("Retry exhausted with no exception")


class TimeoutEnforcer:
    """Enforces execution timeouts using asyncio.wait_for."""

    def __init__(self, timeout_seconds: int):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0")
        self.timeout_seconds = timeout_seconds

    async def execute_with_timeout(
        self,
        coro,
        tool_id: str = "unknown",
    ) -> Any:
        """
        Execute coroutine with timeout enforcement.

        Raises asyncio.TimeoutError if timeout exceeded.
        """
        try:
            logger.debug(
                "timeout.start",
                tool_id=tool_id,
                timeout_seconds=self.timeout_seconds,
            )

            start = time.time()
            result = await asyncio.wait_for(coro, timeout=self.timeout_seconds)
            duration = time.time() - start

            logger.debug(
                "timeout.complete",
                tool_id=tool_id,
                duration_seconds=duration,
            )
            return result

        except asyncio.TimeoutError:
            logger.warning(
                "timeout.exceeded",
                tool_id=tool_id,
                timeout_seconds=self.timeout_seconds,
            )
            raise


class FailureClassifier:
    """Classifies tool errors into recoverability categories."""

    @staticmethod
    def classify(error: Exception) -> FailureRecoverability:
        """
        Classify error by recoverability using error type hierarchy.

        Transient (recoverable): ToolTimeoutError, ToolConnectionError, TimeoutError, ConnectionError
        Permanent (not recoverable): ToolPermissionError, ToolValidationError, CircuitBreakerOpenError, PermissionError
        Unknown: Default to RECOVERABLE
        """
        # Use RECOVERABLE attribute from error class if defined
        if hasattr(error, "RECOVERABLE"):
            recoverable = error.RECOVERABLE  # type: ignore
            if recoverable:
                return FailureRecoverability.RECOVERABLE
            else:
                return FailureRecoverability.PERMANENT

        # Type-based classification for tool exceptions
        if isinstance(error, (ToolTimeoutError, ToolConnectionError)):
            return FailureRecoverability.RECOVERABLE

        if isinstance(
            error, (ToolPermissionError, ToolValidationError, CircuitBreakerOpenError)
        ):
            return FailureRecoverability.PERMANENT

        # Type-based classification for standard library exceptions
        if isinstance(error, (asyncio.TimeoutError, TimeoutError, ConnectionError)):
            return FailureRecoverability.RECOVERABLE

        if isinstance(error, PermissionError):
            return FailureRecoverability.PERMANENT

        # Default: assume recoverable for unknown errors (including ValueError)
        logger.debug(
            "failure_classifier.unknown_error",
            error_type=type(error).__name__,
            error_msg=str(error),
            classified_as="recoverable",
        )
        return FailureRecoverability.RECOVERABLE

    @staticmethod
    def should_retry(error: Exception) -> bool:
        """Shorthand: check if error is recoverable."""
        return (
            FailureClassifier.classify(error)
            == FailureRecoverability.RECOVERABLE
        )


@dataclass
class ResilienceContext:
    """
    Context for a resilient tool invocation.

    Tracks retry attempts, circuit breaker state, and timing.
    """

    tool_id: str
    circuit_breaker: CircuitBreaker
    retry_engine: RetryEngine
    timeout_enforcer: TimeoutEnforcer

    attempt_count: int = 0
    start_time: Optional[float] = None
    duration_ms: int = 0
    last_error: Optional[Exception] = None
    error_classification: Optional[FailureRecoverability] = None

    async def execute(
        self,
        func: Callable[..., Any],
        *args,
        **kwargs,
    ) -> Any:
        """
        Execute function with full resilience stack:
        1. Check circuit breaker
        2. Execute with timeout
        3. Apply retry with backoff
        4. Record success/failure
        """
        if self.circuit_breaker.is_open():
            logger.warning(
                "resilience.circuit_breaker_open",
                tool_id=self.tool_id,
            )
            raise RuntimeError(
                f"Circuit breaker open for tool {self.tool_id}"
            )

        self.start_time = time.time()

        try:
            # Create timeout wrapper
            async def with_timeout():
                return await self.timeout_enforcer.execute_with_timeout(
                    func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else asyncio.sleep(0),
                    tool_id=self.tool_id,
                )

            # Execute with retry
            result = await self.retry_engine.execute_with_retry(
                with_timeout,
                tool_id=self.tool_id,
            )

            self.circuit_breaker.record_success()
            self.duration_ms = int((time.time() - self.start_time) * 1000)

            logger.info(
                "resilience.success",
                tool_id=self.tool_id,
                duration_ms=self.duration_ms,
                attempt_count=self.attempt_count,
            )

            return result

        except Exception as e:
            self.last_error = e
            self.error_classification = FailureClassifier.classify(e)
            self.duration_ms = int((time.time() - self.start_time) * 1000)

            self.circuit_breaker.record_failure(e)

            logger.error(
                "resilience.failure",
                tool_id=self.tool_id,
                error=str(e),
                error_type=type(e).__name__,
                error_classification=self.error_classification.value,
                duration_ms=self.duration_ms,
            )

            raise
