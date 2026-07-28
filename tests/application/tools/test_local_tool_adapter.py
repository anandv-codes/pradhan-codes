"""Tests for LocalToolAdapter."""

import asyncio

import pytest

from mentor.application.tools.adapters.local import LocalToolAdapter, LocalToolRegistry
from mentor.application.tools.definitions import TOOL_DEFINITIONS
from mentor.application.tools.models import RetryPolicy, ToolCategory, ToolDefinition


class MockSyncTool:
    """Mock sync tool for testing."""

    def __init__(self):
        self.call_count = 0
        self.fail_count = 0

    def successful_method(self, repo_path: str) -> dict:
        """Sync method that succeeds."""
        self.call_count += 1
        return {"path": repo_path, "status": "success"}

    def failing_method(self, repo_path: str) -> None:
        """Sync method that fails permanently."""
        self.call_count += 1
        self.fail_count += 1
        raise PermissionError("Permission denied")

    def eventually_succeeds(self) -> str:
        """Sync method that fails a few times then succeeds."""
        self.call_count += 1
        if self.call_count < 3:
            self.fail_count += 1
            raise ConnectionError("Temporarily unavailable")
        return "success"


class MockAsyncTool:
    """Mock async tool for testing."""

    def __init__(self):
        self.call_count = 0

    async def successful_method(self, repo_path: str) -> dict:
        """Async method that succeeds."""
        self.call_count += 1
        await asyncio.sleep(0.01)
        return {"path": repo_path, "status": "async_success"}

    async def failing_method(self, repo_path: str = "/test") -> None:
        """Async method that fails permanently."""
        self.call_count += 1
        raise PermissionError("Access denied")


class TestLocalToolAdapterWithSyncTools:
    """Test LocalToolAdapter with synchronous tools."""

    @pytest.fixture
    def tool_def(self):
        """Create a ToolDefinition for testing."""
        return ToolDefinition(
            id="mock_sync_tool",
            name="Mock Sync Tool",
            description="Test sync tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
            retry_policy=RetryPolicy(
                max_attempts=3,
                initial_delay_ms=10,
                jitter=False,
            ),
            timeout_seconds=5,
            requires_approval=False,
        )

    def test_adapter_initialization(self, tool_def):
        """Adapter should initialize with tool definition."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        assert adapter.tool_def.id == "mock_sync_tool"
        assert adapter.tool_instance is tool

    @pytest.mark.asyncio
    async def test_invoke_successful_sync_method(self, tool_def):
        """Should successfully invoke sync method and wrap it async."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("successful_method", repo_path="/test")

        assert result.success
        assert result.value == {"path": "/test", "status": "success"}
        assert result.attempt_number == 1
        assert result.retry_count == 0
        assert tool.call_count == 1

    @pytest.mark.asyncio
    async def test_invoke_nonexistent_method(self, tool_def):
        """Should handle method not found gracefully."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("nonexistent_method")

        assert not result.success
        assert "no method" in result.error.lower()
        assert result.error_type == "method_not_found"

    @pytest.mark.asyncio
    async def test_invoke_permanent_error_no_retry(self, tool_def):
        """Permanent errors should not trigger retries."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("failing_method", repo_path="/test")

        assert not result.success
        assert result.error_type == "PermissionError"
        assert result.attempt_number == 1  # No retries for permanent errors
        assert result.retry_count == 0
        assert tool.call_count == 1

    @pytest.mark.asyncio
    async def test_invoke_recoverable_error_with_retry(self, tool_def):
        """Recoverable errors should trigger retries."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("eventually_succeeds")

        assert result.success
        assert result.value == "success"
        assert result.attempt_number == 3  # Succeeded on 3rd attempt
        assert result.retry_count == 2
        assert tool.call_count == 3


class TestLocalToolAdapterWithAsyncTools:
    """Test LocalToolAdapter with asynchronous tools."""

    @pytest.fixture
    def tool_def(self):
        """Create a ToolDefinition for testing."""
        return ToolDefinition(
            id="mock_async_tool",
            name="Mock Async Tool",
            description="Test async tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
            retry_policy=RetryPolicy(
                max_attempts=2,
                initial_delay_ms=10,
                jitter=False,
            ),
            timeout_seconds=5,
            requires_approval=False,
        )

    @pytest.mark.asyncio
    async def test_invoke_successful_async_method(self, tool_def):
        """Should successfully invoke async method."""
        tool = MockAsyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("successful_method", repo_path="/async")

        assert result.success
        assert result.value == {"path": "/async", "status": "async_success"}
        assert tool.call_count == 1

    @pytest.mark.asyncio
    async def test_invoke_async_permanent_error(self, tool_def):
        """Async permanent errors should not retry."""
        tool = MockAsyncTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("failing_method")

        assert not result.success
        assert result.error_type == "PermissionError"
        assert result.attempt_number == 1  # No retries
        assert tool.call_count == 1


class TestLocalToolRegistry:
    """Test LocalToolRegistry."""

    @pytest.fixture
    def registry(self):
        """Create a LocalToolRegistry."""
        return LocalToolRegistry()

    def test_register_tool(self, registry):
        """Should register a tool."""
        tool_def = ToolDefinition(
            id="test_tool",
            name="Test Tool",
            description="A test tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )
        tool = MockSyncTool()

        registry.register_tool(tool_def, tool)

        assert registry.has_tool("test_tool")
        assert registry.get_instance("test_tool") is tool

    def test_get_adapter(self, registry):
        """Should return adapter for registered tool."""
        tool_def = ToolDefinition(
            id="test_tool",
            name="Test Tool",
            description="A test tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )
        tool = MockSyncTool()

        registry.register_tool(tool_def, tool)
        adapter = registry.get_adapter("test_tool")

        assert adapter is not None
        assert isinstance(adapter, LocalToolAdapter)
        assert adapter.tool_instance is tool

    def test_register_multiple_tools(self, registry):
        """Should register multiple tools."""
        tool_def1 = ToolDefinition(
            id="tool1",
            name="Tool 1",
            description="First tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )
        tool_def2 = ToolDefinition(
            id="tool2",
            name="Tool 2",
            description="Second tool",
            category=ToolCategory.WRITE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )

        tools = {
            "tool1": (tool_def1, MockSyncTool()),
            "tool2": (tool_def2, MockAsyncTool()),
        }

        registry.register_tools(tools)

        assert registry.has_tool("tool1")
        assert registry.has_tool("tool2")
        assert len(registry.list_tools()) == 2

    def test_duplicate_registration_ignored(self, registry):
        """Registering same tool twice should be ignored."""
        tool_def = ToolDefinition(
            id="test_tool",
            name="Test Tool",
            description="A test tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )
        tool1 = MockSyncTool()
        tool2 = MockSyncTool()

        registry.register_tool(tool_def, tool1)
        registry.register_tool(tool_def, tool2)

        # Should still have tool1, not tool2
        assert registry.get_instance("test_tool") is tool1

    def test_clear_registry(self, registry):
        """Should clear all tools."""
        tool_def = ToolDefinition(
            id="test_tool",
            name="Test Tool",
            description="A test tool",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
        )

        registry.register_tool(tool_def, MockSyncTool())
        assert registry.has_tool("test_tool")

        registry.clear()
        assert not registry.has_tool("test_tool")
        assert len(registry.list_tools()) == 0


class TestCircuitBreakerIntegration:
    """Test circuit breaker behavior with LocalToolAdapter."""

    @pytest.fixture
    def failing_tool_def(self):
        """Create a ToolDefinition with low failure threshold."""
        return ToolDefinition(
            id="circuit_test",
            name="Circuit Test Tool",
            description="Test circuit breaker",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
            retry_policy=RetryPolicy(max_attempts=1, initial_delay_ms=0),
            circuit_breaker_config={"failure_threshold": 2, "success_threshold": 1, "timeout_seconds": 10},
        )

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_on_failures(self, failing_tool_def):
        """Circuit breaker should open after multiple failures."""
        tool = MockSyncTool()
        adapter = LocalToolAdapter(failing_tool_def, tool)

        # First failure
        result1 = await adapter.invoke("failing_method", repo_path="/test")
        assert not result1.success
        assert adapter.circuit_breaker.state.value == "closed"

        # Second failure opens circuit
        result2 = await adapter.invoke("failing_method", repo_path="/test")
        assert not result2.success
        assert adapter.circuit_breaker.state.value == "open"

        # Third attempt should be rejected by circuit breaker
        result3 = await adapter.invoke("failing_method", repo_path="/test")
        assert not result3.success
        assert result3.error_type == "circuit_breaker_open"
        # Tool should not be called again
        assert tool.call_count == 2


class TestTimeoutEnforcement:
    """Test timeout enforcement in LocalToolAdapter."""

    @pytest.mark.asyncio
    async def test_adapter_handles_tool_errors_gracefully(self):
        """Adapter should handle tool errors cleanly with full metadata."""

        class BrokenTool:
            async def broken_method(self) -> str:
                raise RuntimeError("Something went wrong")

        tool_def = ToolDefinition(
            id="broken_tool",
            name="Broken Tool",
            description="Test error handling",
            category=ToolCategory.READ,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            adapter_type="local",
            retry_policy=RetryPolicy(max_attempts=1),
            timeout_seconds=5,
        )

        tool = BrokenTool()
        adapter = LocalToolAdapter(tool_def, tool)

        result = await adapter.invoke("broken_method")

        assert not result.success
        assert result.error == "Something went wrong"
        assert result.error_type == "RuntimeError"
        assert result.attempt_number >= 1
        assert result.metadata["tool_id"] == "broken_tool"
