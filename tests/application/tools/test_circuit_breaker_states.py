"""Test circuit breaker 3-state machine (CLOSED, OPEN, HALF_OPEN)."""

import time
from datetime import UTC, datetime, timedelta

import pytest

from mentor.application.tools.resilience import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerState,
)


class TestCircuitBreakerInitialization:
    """Test circuit breaker initialization and state."""

    def test_initial_state_closed(self):
        """Circuit breaker should start in CLOSED state."""
        cb = CircuitBreaker("test_tool")
        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.metrics.total_calls == 0
        assert cb.metrics.consecutive_failures == 0

    def test_custom_config(self):
        """Custom configuration should be respected."""
        config = CircuitBreakerConfig(
            failure_threshold=10,
            success_threshold=5,
            timeout_seconds=120,
        )
        cb = CircuitBreaker("test_tool", config)
        assert cb.config.failure_threshold == 10
        assert cb.config.success_threshold == 5
        assert cb.config.timeout_seconds == 120

    def test_is_open_when_closed(self):
        """is_open() should return False when CLOSED."""
        cb = CircuitBreaker("test_tool")
        assert not cb.is_open()


class TestClosedToOpenTransition:
    """Test CLOSED → OPEN transition when failures exceed threshold."""

    def test_single_failure_stays_closed(self):
        """Single failure should not open circuit."""
        cb = CircuitBreaker("test_tool", CircuitBreakerConfig(failure_threshold=3))
        cb.record_failure(ValueError("test error"))

        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.metrics.consecutive_failures == 1

    def test_threshold_failures_opens_circuit(self):
        """Reaching failure threshold should open circuit."""
        cb = CircuitBreaker("test_tool", CircuitBreakerConfig(failure_threshold=3))

        for i in range(3):
            cb.record_failure(ValueError(f"error {i}"))

        assert cb.state == CircuitBreakerState.OPEN
        assert cb.metrics.consecutive_failures == 3

    def test_failures_below_threshold_stay_closed(self):
        """Failures below threshold should keep circuit closed."""
        cb = CircuitBreaker("test_tool", CircuitBreakerConfig(failure_threshold=5))

        for i in range(4):
            cb.record_failure(ValueError(f"error {i}"))

        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.metrics.consecutive_failures == 4

    def test_success_resets_failure_count(self):
        """Success should reset consecutive failure counter."""
        cb = CircuitBreaker("test_tool", CircuitBreakerConfig(failure_threshold=3))

        cb.record_failure(ValueError("error 1"))
        cb.record_failure(ValueError("error 2"))
        assert cb.metrics.consecutive_failures == 2

        cb.record_success()
        assert cb.metrics.consecutive_failures == 0

    def test_failure_after_success_starts_new_count(self):
        """Failures should restart counting after success."""
        cb = CircuitBreaker("test_tool", CircuitBreakerConfig(failure_threshold=3))

        cb.record_failure(ValueError("error 1"))
        cb.record_failure(ValueError("error 2"))
        assert cb.state == CircuitBreakerState.CLOSED  # Not yet at threshold

        cb.record_success()
        assert cb.metrics.consecutive_failures == 0  # Counter reset

        cb.record_failure(ValueError("error 3"))
        cb.record_failure(ValueError("error 4"))
        assert cb.state == CircuitBreakerState.CLOSED  # Need 3 to open
        assert cb.metrics.consecutive_failures == 2


class TestOpenToHalfOpenTransition:
    """Test OPEN → HALF_OPEN transition after timeout."""

    def test_open_circuit_stays_open_before_timeout(self):
        """Circuit should stay OPEN before timeout elapses."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            timeout_seconds=60,
        )
        cb = CircuitBreaker("test_tool", config)

        cb.record_failure(ValueError("error"))
        assert cb.state == CircuitBreakerState.OPEN

        # Check immediately - should still be OPEN
        assert cb.is_open()
        assert cb.state == CircuitBreakerState.OPEN

    def test_open_circuit_transitions_to_half_open_after_timeout(self):
        """Circuit should transition to HALF_OPEN after timeout."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            timeout_seconds=1,  # 1 second timeout for testing
        )
        cb = CircuitBreaker("test_tool", config)

        # Open circuit
        cb.record_failure(ValueError("error"))
        assert cb.state == CircuitBreakerState.OPEN

        # Wait for timeout
        time.sleep(1.1)

        # Check is_open() - should trigger transition
        is_open = cb.is_open()
        assert not is_open  # Should return False (not open anymore)
        assert cb.state == CircuitBreakerState.HALF_OPEN

    def test_half_open_state_recorded(self):
        """HALF_OPEN state should be recorded in transitions."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        cb.record_failure(ValueError("error"))
        time.sleep(1.1)
        cb.is_open()  # Triggers transition

        states = [state for _, state in cb.metrics.state_changes]
        assert CircuitBreakerState.HALF_OPEN in states


class TestHalfOpenToClosedTransition:
    """Test HALF_OPEN → CLOSED transition when successes reach threshold."""

    def test_single_success_in_half_open_not_enough(self):
        """Single success in HALF_OPEN should not close circuit."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            success_threshold=2,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        # Move to HALF_OPEN
        cb.record_failure(ValueError("error"))
        time.sleep(1.1)
        cb.is_open()

        # Record one success
        cb.record_success()

        assert cb.state == CircuitBreakerState.HALF_OPEN
        assert cb.metrics.consecutive_successes == 1

    def test_successes_reach_threshold_closes_circuit(self):
        """Reaching success threshold in HALF_OPEN should close circuit."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            success_threshold=2,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        # Move to HALF_OPEN
        cb.record_failure(ValueError("error"))
        time.sleep(1.1)
        cb.is_open()

        # Record successes
        cb.record_success()
        assert cb.state == CircuitBreakerState.HALF_OPEN

        cb.record_success()
        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.metrics.consecutive_successes == 2


class TestHalfOpenToOpenTransition:
    """Test HALF_OPEN → OPEN transition on failure."""

    def test_failure_in_half_open_reopens_circuit(self):
        """Single failure in HALF_OPEN should immediately reopen circuit."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            success_threshold=2,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        # Move to HALF_OPEN
        cb.record_failure(ValueError("error 1"))
        time.sleep(1.1)
        cb.is_open()

        assert cb.state == CircuitBreakerState.HALF_OPEN

        # Record failure - should reopen immediately
        cb.record_failure(ValueError("error 2"))

        assert cb.state == CircuitBreakerState.OPEN
        assert cb.metrics.consecutive_failures == 1
        assert cb.metrics.consecutive_successes == 0


class TestCircuitBreakerMetrics:
    """Test metrics tracking."""

    def test_total_calls_incremented(self):
        """Each success/failure should increment total_calls."""
        cb = CircuitBreaker("test_tool")

        cb.record_success()
        assert cb.metrics.total_calls == 1

        cb.record_failure(ValueError("error"))
        assert cb.metrics.total_calls == 2

        cb.record_success()
        assert cb.metrics.total_calls == 3

    def test_success_failure_counts(self):
        """Success and failure counts should be tracked separately."""
        cb = CircuitBreaker("test_tool")

        cb.record_success()
        cb.record_success()
        cb.record_failure(ValueError("error"))
        cb.record_success()

        assert cb.metrics.total_successes == 3
        assert cb.metrics.total_failures == 1

    def test_last_failure_time_recorded(self):
        """last_failure_time should be set on failure."""
        cb = CircuitBreaker("test_tool")

        before = datetime.now(UTC)
        cb.record_failure(ValueError("error"))
        after = datetime.now(UTC)

        assert cb.metrics.last_failure_time is not None
        assert before <= cb.metrics.last_failure_time <= after

    def test_state_transitions_recorded(self):
        """All state transitions should be recorded with timestamps."""
        config = CircuitBreakerConfig(
            failure_threshold=1,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        cb.record_failure(ValueError("error"))
        time.sleep(1.1)
        cb.is_open()

        transitions = cb.metrics.state_changes
        assert len(transitions) >= 2  # At least CLOSED→OPEN and OPEN→HALF_OPEN

        states = [state for _, state in transitions]
        assert CircuitBreakerState.OPEN in states
        assert CircuitBreakerState.HALF_OPEN in states


class TestCircuitBreakerReset:
    """Test reset functionality."""

    def test_reset_returns_to_closed(self):
        """Reset should return circuit to CLOSED state."""
        config = CircuitBreakerConfig(failure_threshold=1)
        cb = CircuitBreaker("test_tool", config)

        cb.record_failure(ValueError("error"))
        assert cb.state == CircuitBreakerState.OPEN

        cb.reset()

        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.metrics.total_calls == 0
        assert cb.metrics.consecutive_failures == 0

    def test_reset_clears_metrics(self):
        """Reset should clear all metrics."""
        config = CircuitBreakerConfig(failure_threshold=1)
        cb = CircuitBreaker("test_tool", config)

        cb.record_success()
        cb.record_success()
        cb.record_failure(ValueError("error"))

        cb.reset()

        assert cb.metrics.total_calls == 0
        assert cb.metrics.total_successes == 0
        assert cb.metrics.total_failures == 0
        assert cb.metrics.state_changes == []


class TestCompleteCircuitBreakerCycle:
    """Test complete cycle: CLOSED → OPEN → HALF_OPEN → CLOSED."""

    def test_full_cycle(self):
        """Circuit should complete full cycle."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            success_threshold=1,
            timeout_seconds=1,
        )
        cb = CircuitBreaker("test_tool", config)

        # CLOSED state
        assert cb.state == CircuitBreakerState.CLOSED

        # Record failures → OPEN
        cb.record_failure(ValueError("error 1"))
        cb.record_failure(ValueError("error 2"))
        assert cb.state == CircuitBreakerState.OPEN

        # Wait for timeout and check → HALF_OPEN
        time.sleep(1.1)
        is_open = cb.is_open()
        assert not is_open
        assert cb.state == CircuitBreakerState.HALF_OPEN

        # Record success → CLOSED
        cb.record_success()
        assert cb.state == CircuitBreakerState.CLOSED

        # Should accept new requests
        assert not cb.is_open()
