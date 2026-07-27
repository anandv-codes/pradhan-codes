"""Test timeout enforcement using asyncio.wait_for."""

import asyncio

import pytest

from mentor.application.tools.resilience import TimeoutEnforcer


class TestTimeoutEnforcerInitialization:
    """Test timeout enforcer initialization."""

    def test_valid_timeout(self):
        """Valid timeout should initialize."""
        enforcer = TimeoutEnforcer(timeout_seconds=30)
        assert enforcer.timeout_seconds == 30

    def test_zero_timeout_fails(self):
        """Zero timeout should fail."""
        with pytest.raises(ValueError, match="timeout_seconds must be > 0"):
            TimeoutEnforcer(timeout_seconds=0)

    def test_negative_timeout_fails(self):
        """Negative timeout should fail."""
        with pytest.raises(ValueError, match="timeout_seconds must be > 0"):
            TimeoutEnforcer(timeout_seconds=-10)


@pytest.mark.asyncio
class TestTimeoutExecution:
    """Test execution with timeout enforcement."""

    async def test_execution_completes_before_timeout(self):
        """Fast execution should complete successfully."""
        enforcer = TimeoutEnforcer(timeout_seconds=1)

        async def fast_operation():
            await asyncio.sleep(0.1)
            return "success"

        result = await enforcer.execute_with_timeout(
            fast_operation(),
            tool_id="test",
        )

        assert result == "success"

    async def test_execution_exceeds_timeout(self):
        """Slow execution should raise TimeoutError."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.1)

        async def slow_operation():
            await asyncio.sleep(1.0)
            return "should not reach"

        with pytest.raises(asyncio.TimeoutError):
            await enforcer.execute_with_timeout(
                slow_operation(),
                tool_id="test",
            )

    async def test_exact_timeout_boundary(self):
        """Execution at timeout boundary should complete."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.2)

        async def boundary_operation():
            await asyncio.sleep(0.1)
            return "completed"

        result = await enforcer.execute_with_timeout(
            boundary_operation(),
            tool_id="test",
        )

        assert result == "completed"

    async def test_multiple_concurrent_timeouts(self):
        """Multiple concurrent operations should respect individual timeouts."""
        enforcer1 = TimeoutEnforcer(timeout_seconds=0.1)
        enforcer2 = TimeoutEnforcer(timeout_seconds=1.0)

        async def operation1():
            await asyncio.sleep(0.05)
            return "fast"

        async def operation2():
            await asyncio.sleep(0.5)
            return "medium"

        results = await asyncio.gather(
            enforcer1.execute_with_timeout(operation1(), tool_id="fast"),
            enforcer2.execute_with_timeout(operation2(), tool_id="medium"),
        )

        assert results == ["fast", "medium"]

    async def test_timeout_cancels_operation(self):
        """Timeout should cancel the underlying operation."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.1)

        operation_cancelled = False

        async def cancellable_operation():
            nonlocal operation_cancelled
            try:
                await asyncio.sleep(1.0)
            except asyncio.CancelledError:
                operation_cancelled = True
                raise

        with pytest.raises(asyncio.TimeoutError):
            await enforcer.execute_with_timeout(
                cancellable_operation(),
                tool_id="test",
            )

        await asyncio.sleep(0.2)  # Allow cancellation to propagate
        assert operation_cancelled


@pytest.mark.asyncio
class TestTimeoutWithDifferentDurations:
    """Test timeout with various timeout durations."""

    async def test_very_short_timeout(self):
        """Very short timeout (1ms) should trigger."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.001)

        async def operation():
            await asyncio.sleep(0.1)
            return "should timeout"

        with pytest.raises(asyncio.TimeoutError):
            await enforcer.execute_with_timeout(
                operation(),
                tool_id="test",
            )

    async def test_very_long_timeout(self):
        """Very long timeout should allow slow operations."""
        enforcer = TimeoutEnforcer(timeout_seconds=10)

        async def slow_but_acceptable():
            await asyncio.sleep(0.2)
            return "completed"

        result = await enforcer.execute_with_timeout(
            slow_but_acceptable(),
            tool_id="test",
        )

        assert result == "completed"


@pytest.mark.asyncio
class TestTimeoutWithExceptions:
    """Test timeout behavior with exceptions."""

    async def test_exception_before_timeout(self):
        """Exceptions before timeout should be raised, not TimeoutError."""
        enforcer = TimeoutEnforcer(timeout_seconds=1)

        async def failing_operation():
            await asyncio.sleep(0.1)
            raise ValueError("Operation failed")

        with pytest.raises(ValueError, match="Operation failed"):
            await enforcer.execute_with_timeout(
                failing_operation(),
                tool_id="test",
            )

    async def test_exception_vs_timeout_precedence(self):
        """Timeout should take precedence if both could happen."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.1)

        async def slow_failing():
            await asyncio.sleep(1.0)
            raise ValueError("Would fail if not timed out")

        with pytest.raises(asyncio.TimeoutError):
            await enforcer.execute_with_timeout(
                slow_failing(),
                tool_id="test",
            )


@pytest.mark.asyncio
class TestTimeoutContext:
    """Test timeout in different contexts."""

    async def test_timeout_in_nested_context(self):
        """Timeout should work in nested async contexts."""
        enforcer = TimeoutEnforcer(timeout_seconds=0.5)

        async def nested_operation():
            async def inner():
                await asyncio.sleep(0.2)
                return "inner success"

            result = await inner()
            return f"outer: {result}"

        result = await enforcer.execute_with_timeout(
            nested_operation(),
            tool_id="test",
        )

        assert result == "outer: inner success"

    async def test_timeout_with_gather(self):
        """Timeout should work with asyncio.gather."""
        enforcer = TimeoutEnforcer(timeout_seconds=1)

        async def subtask(n):
            await asyncio.sleep(0.1 * n)
            return f"task {n}"

        async def gather_operations():
            return await asyncio.gather(
                subtask(1),
                subtask(2),
                subtask(3),
            )

        result = await enforcer.execute_with_timeout(
            gather_operations(),
            tool_id="test",
        )

        assert result == ["task 1", "task 2", "task 3"]
