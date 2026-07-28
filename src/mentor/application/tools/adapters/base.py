"""Base class for tool adapters."""

from abc import ABC, abstractmethod
from typing import Any, Optional

from mentor.application.tools.models import ToolDefinition, ToolResult
from mentor.application.tools.resilience import (
    CircuitBreaker,
    CircuitBreakerConfig,
    FailureClassifier,
    RetryEngine,
    TimeoutEnforcer,
)
from mentor.application.tools.resilience import RetryPolicy as ResilienceRetryPolicy


def _to_resilience_retry_policy(policy) -> ResilienceRetryPolicy:
    """Convert Pydantic RetryPolicy to dataclass RetryPolicy."""
    # Pydantic RetryPolicy has: max_attempts, initial_delay_ms, max_delay_ms, backoff_multiplier, jitter (bool)
    # Resilience RetryPolicy has: max_attempts, initial_delay_ms, max_delay_ms, backoff_multiplier, jitter_factor (float)
    return ResilienceRetryPolicy(
        max_attempts=policy.max_attempts,
        initial_delay_ms=policy.initial_delay_ms,
        max_delay_ms=policy.max_delay_ms,
        backoff_multiplier=policy.backoff_multiplier,
        jitter_factor=0.2 if getattr(policy, "jitter", True) else 0.0,
    )


def _to_resilience_cb_config(config) -> CircuitBreakerConfig:
    """Convert Pydantic CircuitBreakerConfig to dataclass CircuitBreakerConfig."""
    return CircuitBreakerConfig(
        failure_threshold=config.failure_threshold,
        success_threshold=config.success_threshold,
        timeout_seconds=config.timeout_seconds,
    )


class ToolAdapter(ABC):
    """
    Abstract base class for tool adapters.

    Adapters wrap tools and apply resilience patterns (retry, timeout, circuit breaker).
    """

    def __init__(self, tool_def: ToolDefinition):
        """
        Initialize adapter with tool definition.

        Args:
            tool_def: ToolDefinition with retry policy, timeout, circuit breaker config
        """
        self.tool_def = tool_def
        self.retry_engine = RetryEngine(_to_resilience_retry_policy(tool_def.retry_policy))
        self.timeout_enforcer = TimeoutEnforcer(tool_def.timeout_seconds)
        self.circuit_breaker = CircuitBreaker(
            tool_def.id, _to_resilience_cb_config(tool_def.circuit_breaker_config)
        )

    @abstractmethod
    async def invoke(
        self,
        method_name: str,
        **kwargs,
    ) -> ToolResult:
        """
        Invoke tool method with resilience patterns applied.

        Args:
            method_name: Name of method to invoke on wrapped tool
            **kwargs: Arguments to pass to method

        Returns:
            ToolResult with success status, value, and metadata
        """
        pass

    async def _execute_resilient(
        self,
        coro_factory,
        method_name: str,
    ) -> ToolResult:
        """
        Execute a callable with full resilience stack (CB + timeout + retry).

        Args:
            coro_factory: Callable that returns a fresh coroutine each time
            method_name: Name of method being invoked

        Returns:
            ToolResult with execution metadata
        """
        import time

        start_time = time.time()
        attempt = 0

        # Check circuit breaker first
        if self.circuit_breaker.is_open():
            return ToolResult(
                success=False,
                value=None,
                error="Circuit breaker is open",
                error_type="circuit_breaker_open",
                duration_ms=0,
                attempt_number=1,
                retry_count=0,
                metadata={
                    "tool_id": self.tool_def.id,
                    "method": method_name,
                    "reason": "circuit_breaker_open",
                },
            )

        last_error: Exception | None = None

        # Execute with retry and timeout
        for attempt in range(self.retry_engine.policy.max_attempts):
            try:
                result = await self.timeout_enforcer.execute_with_timeout(
                    coro_factory(),
                    tool_id=self.tool_def.id,
                )

                self.circuit_breaker.record_success()
                duration_ms = int((time.time() - start_time) * 1000)

                return ToolResult(
                    success=True,
                    value=result,
                    error=None,
                    error_type=None,
                    duration_ms=duration_ms,
                    attempt_number=attempt + 1,
                    retry_count=attempt,
                    metadata={
                        "tool_id": self.tool_def.id,
                        "method": method_name,
                        "adapter_type": self.__class__.__name__,
                    },
                )

            except Exception as e:
                last_error = e
                classification = FailureClassifier.classify(e)

                # Don't retry permanent errors
                if classification.value == "permanent":
                    self.circuit_breaker.record_failure(e)
                    duration_ms = int((time.time() - start_time) * 1000)

                    return ToolResult(
                        success=False,
                        value=None,
                        error=str(e),
                        error_type=type(e).__name__,
                        duration_ms=duration_ms,
                        attempt_number=attempt + 1,
                        retry_count=attempt,
                        metadata={
                            "tool_id": self.tool_def.id,
                            "method": method_name,
                            "error_classification": "permanent",
                            "adapter_type": self.__class__.__name__,
                        },
                    )

                # For recoverable errors, retry if attempts remaining
                if attempt >= self.retry_engine.policy.max_attempts - 1:
                    self.circuit_breaker.record_failure(e)
                    duration_ms = int((time.time() - start_time) * 1000)

                    return ToolResult(
                        success=False,
                        value=None,
                        error=str(e),
                        error_type=type(e).__name__,
                        duration_ms=duration_ms,
                        attempt_number=attempt + 1,
                        retry_count=attempt,
                        metadata={
                            "tool_id": self.tool_def.id,
                            "method": method_name,
                            "error_classification": classification.value,
                            "adapter_type": self.__class__.__name__,
                        },
                    )

                # Calculate backoff and retry
                delay_ms = self.retry_engine.calculate_delay_ms(attempt)
                import asyncio

                await asyncio.sleep(delay_ms / 1000.0)

        # Should not reach here, but handle edge case
        duration_ms = int((time.time() - start_time) * 1000)
        return ToolResult(
            success=False,
            value=None,
            error=str(last_error) if last_error else "Unknown error",
            error_type=type(last_error).__name__ if last_error else "UnknownError",
            duration_ms=duration_ms,
            attempt_number=attempt + 1,
            retry_count=attempt,
            metadata={
                "tool_id": self.tool_def.id,
                "method": method_name,
                "adapter_type": self.__class__.__name__,
            },
        )

