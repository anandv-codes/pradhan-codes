"""Test retry backoff logic with exponential growth and jitter."""

import pytest

from mentor.application.tools.resilience import RetryEngine, RetryPolicy


class TestRetryPolicyValidation:
    """Validate retry policy configuration."""

    def test_valid_policy(self):
        """Valid policy should not raise."""
        policy = RetryPolicy(
            max_attempts=3,
            initial_delay_ms=100,
            max_delay_ms=30000,
            backoff_multiplier=2.0,
            jitter_factor=0.2,
        )
        policy.validate()  # Should not raise

    def test_max_attempts_zero_fails(self):
        """max_attempts must be >= 1."""
        policy = RetryPolicy(max_attempts=0)
        with pytest.raises(ValueError, match="max_attempts must be >= 1"):
            policy.validate()

    def test_negative_initial_delay_fails(self):
        """initial_delay_ms must be >= 0."""
        policy = RetryPolicy(initial_delay_ms=-10)
        with pytest.raises(ValueError, match="initial_delay_ms must be >= 0"):
            policy.validate()

    def test_max_delay_less_than_initial_fails(self):
        """max_delay_ms must be >= initial_delay_ms."""
        policy = RetryPolicy(initial_delay_ms=100, max_delay_ms=50)
        with pytest.raises(
            ValueError, match="max_delay_ms must be >= initial_delay_ms"
        ):
            policy.validate()

    def test_backoff_multiplier_less_than_one_fails(self):
        """backoff_multiplier must be >= 1.0."""
        policy = RetryPolicy(backoff_multiplier=0.5)
        with pytest.raises(
            ValueError, match="backoff_multiplier must be >= 1.0"
        ):
            policy.validate()

    def test_jitter_factor_invalid_range_fails(self):
        """jitter_factor must be between 0 and 1."""
        policy = RetryPolicy(jitter_factor=1.5)
        with pytest.raises(
            ValueError, match="jitter_factor must be between 0 and 1"
        ):
            policy.validate()


class TestExponentialBackoff:
    """Test exponential backoff calculation."""

    def test_backoff_grows_exponentially(self):
        """Each attempt should have higher base delay."""
        policy = RetryPolicy(
            max_attempts=5,
            initial_delay_ms=100,
            max_delay_ms=10000,
            backoff_multiplier=2.0,
            jitter_factor=0.0,  # No jitter for deterministic test
        )
        engine = RetryEngine(policy)

        delays = [engine.calculate_delay_ms(i) for i in range(4)]

        # Attempt 0: 100
        # Attempt 1: 200
        # Attempt 2: 400
        # Attempt 3: 800
        assert delays[0] == 100
        assert delays[1] == 200
        assert delays[2] == 400
        assert delays[3] == 800

    def test_backoff_caps_at_max(self):
        """Backoff should not exceed max_delay_ms."""
        policy = RetryPolicy(
            max_attempts=10,
            initial_delay_ms=100,
            max_delay_ms=1000,
            backoff_multiplier=2.0,
            jitter_factor=0.0,
        )
        engine = RetryEngine(policy)

        delays = [engine.calculate_delay_ms(i) for i in range(6)]

        # Attempt 0: 100
        # Attempt 1: 200
        # Attempt 2: 400
        # Attempt 3: 800
        # Attempt 4: 1600 → capped to 1000
        # Attempt 5: 3200 → capped to 1000
        assert delays[0] == 100
        assert delays[1] == 200
        assert delays[2] == 400
        assert delays[3] == 800
        assert delays[4] == 1000
        assert delays[5] == 1000


class TestJitter:
    """Test jitter randomization."""

    def test_jitter_creates_variance(self):
        """With jitter, same attempt should produce different delays."""
        policy = RetryPolicy(
            initial_delay_ms=100,
            backoff_multiplier=2.0,
            jitter_factor=0.5,  # ±50%
        )
        engine = RetryEngine(policy)

        # Run multiple times to collect different values
        delays = [engine.calculate_delay_ms(0) for _ in range(10)]
        delays_set = set(delays)

        # With ±50% jitter on 100ms: 50-150ms
        # Should have variance (multiple different values)
        assert len(delays_set) > 1
        assert all(50 <= d <= 150 for d in delays)

    def test_zero_jitter_deterministic(self):
        """With zero jitter, same attempt always produces same delay."""
        policy = RetryPolicy(
            initial_delay_ms=100,
            backoff_multiplier=2.0,
            jitter_factor=0.0,
        )
        engine = RetryEngine(policy)

        delays = [engine.calculate_delay_ms(1) for _ in range(10)]

        # All should be identical (200ms)
        assert len(set(delays)) == 1
        assert delays[0] == 200

    def test_jitter_bounds_respected(self):
        """Jitter should not exceed bounds."""
        policy = RetryPolicy(
            initial_delay_ms=100,
            max_delay_ms=30000,
            backoff_multiplier=2.0,
            jitter_factor=0.2,  # ±20%
        )
        engine = RetryEngine(policy)

        # For attempt 0: base=100, bounds=[80, 120]
        for _ in range(100):
            delay = engine.calculate_delay_ms(0)
            assert 80 <= delay <= 120

        # For attempt 5: base=3200, bounds=[2560, 3840]
        for _ in range(100):
            delay = engine.calculate_delay_ms(5)
            assert 2560 <= delay <= 3840


@pytest.mark.asyncio
class TestRetryEngineExecution:
    """Test retry engine execution with simulated failures."""

    async def test_immediate_success(self):
        """Function succeeding on first attempt should not retry."""
        policy = RetryPolicy(max_attempts=3, initial_delay_ms=10)
        engine = RetryEngine(policy)

        attempt_count = 0

        async def successful_func():
            nonlocal attempt_count
            attempt_count += 1
            return "success"

        result = await engine.execute_with_retry(successful_func, tool_id="test")

        assert result == "success"
        assert attempt_count == 1

    async def test_fail_then_succeed(self):
        """Function failing once then succeeding should retry once."""
        policy = RetryPolicy(max_attempts=3, initial_delay_ms=10)
        engine = RetryEngine(policy)

        attempt_count = 0

        async def eventually_succeeds():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                raise ValueError("First attempt fails")
            return "success"

        result = await engine.execute_with_retry(
            eventually_succeeds, tool_id="test"
        )

        assert result == "success"
        assert attempt_count == 2

    async def test_all_attempts_fail(self):
        """Function failing on all attempts should raise."""
        policy = RetryPolicy(max_attempts=3, initial_delay_ms=10)
        engine = RetryEngine(policy)

        attempt_count = 0

        async def always_fails():
            nonlocal attempt_count
            attempt_count += 1
            raise ValueError(f"Failure {attempt_count}")

        with pytest.raises(ValueError, match="Failure 3"):
            await engine.execute_with_retry(always_fails, tool_id="test")

        assert attempt_count == 3

    async def test_single_attempt_no_retry(self):
        """With max_attempts=1, no retries should occur."""
        policy = RetryPolicy(max_attempts=1, initial_delay_ms=10)
        engine = RetryEngine(policy)

        attempt_count = 0

        async def sometimes_fails():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                raise ValueError("Fails immediately")
            return "would succeed on retry"

        with pytest.raises(ValueError):
            await engine.execute_with_retry(sometimes_fails, tool_id="test")

        assert attempt_count == 1


class TestCalculateDelayEdgeCases:
    """Test edge cases in delay calculation."""

    def test_negative_attempt_fails(self):
        """Negative attempt number should raise."""
        policy = RetryPolicy()
        engine = RetryEngine(policy)

        with pytest.raises(ValueError, match="attempt must be >= 0"):
            engine.calculate_delay_ms(-1)

    def test_zero_initial_delay(self):
        """Zero initial delay should work (for no-retry policies)."""
        policy = RetryPolicy(
            max_attempts=1,
            initial_delay_ms=0,
            jitter_factor=0.0,
        )
        engine = RetryEngine(policy)

        delay = engine.calculate_delay_ms(0)
        assert delay == 0

    def test_large_backoff_multiplier(self):
        """Large multiplier should still respect max cap."""
        policy = RetryPolicy(
            initial_delay_ms=1,
            max_delay_ms=1000,
            backoff_multiplier=10.0,
            jitter_factor=0.0,
        )
        engine = RetryEngine(policy)

        # Attempt 0: 1
        # Attempt 1: 10
        # Attempt 2: 100
        # Attempt 3: 1000
        # Attempt 4: 10000 → capped to 1000
        delays = [engine.calculate_delay_ms(i) for i in range(5)]
        assert delays == [1, 10, 100, 1000, 1000]
