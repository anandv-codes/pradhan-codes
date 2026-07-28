"""Tests for MCPToolAdapter.

Uses the `mcp` SDK's own in-memory testing pattern (`Client(server)` connects
directly to an in-memory `MCPServer` object, no real network/subprocess) so
these tests stay hermetic per the project's testing policy.
"""

import pytest

pytest.importorskip("mcp", reason="mcp SDK not installed - run `uv sync` / `pip install mcp`")

from mcp import MCPError
from mcp.server import MCPServer

from mentor.application.tools.adapters.mcp_adapter import MCPToolAdapter
from mentor.application.tools.errors import InvalidToolDefinition
from mentor.application.tools.models import RetryPolicy, ToolCategory, ToolDefinition


def _make_test_server() -> MCPServer:
    """Build a minimal in-memory MCP server exposing a few test tools."""
    server = MCPServer("TestServer")

    @server.tool()
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    @server.tool()
    def always_fails() -> str:
        """A tool that always raises - becomes an is_error result, not a protocol error."""
        raise RuntimeError("boom")

    @server.tool()
    def protocol_error() -> str:
        """A tool that raises MCPError - a protocol-level error, not an is_error result."""
        raise MCPError(-32000, "simulated protocol failure")

    return server


def _tool_def(**overrides) -> ToolDefinition:
    defaults = dict(
        id="mcp_test_tool",
        name="MCP Test Tool",
        description="Test MCP tool",
        category=ToolCategory.READ,
        input_schema={"type": "object"},
        output_schema={"type": "object"},
        adapter_type="mcp",
        retry_policy=RetryPolicy(max_attempts=3, initial_delay_ms=10, jitter=False),
        timeout_seconds=5,
    )
    defaults.update(overrides)
    return ToolDefinition(**defaults)


class TestMCPToolAdapterInitialization:
    """Test MCPToolAdapter constructor validation."""

    def test_raises_when_no_target_or_url(self):
        tool_def = _tool_def()

        with pytest.raises(InvalidToolDefinition):
            MCPToolAdapter(tool_def)

    def test_accepts_mcp_target_override(self):
        server = _make_test_server()
        tool_def = _tool_def()

        adapter = MCPToolAdapter(tool_def, mcp_target=server)

        assert adapter._target is server

    def test_accepts_url_from_tool_def(self):
        tool_def = _tool_def(mcp_server_url="https://example.invalid/mcp")

        adapter = MCPToolAdapter(tool_def)

        assert adapter._target == "https://example.invalid/mcp"


class TestMCPToolAdapterInvoke:
    """Test MCPToolAdapter.invoke against an in-memory MCP server."""

    @pytest.mark.asyncio
    async def test_successful_tool_call_returns_structured_content(self):
        server = _make_test_server()
        adapter = MCPToolAdapter(_tool_def(), mcp_target=server)

        result = await adapter.invoke("add", a=1, b=2)

        assert result.success
        assert result.value == {"result": 3}
        assert result.attempt_number == 1
        assert result.retry_count == 0

    @pytest.mark.asyncio
    async def test_tool_exception_becomes_is_error_result_no_retry_benefit_but_classified(self):
        server = _make_test_server()
        adapter = MCPToolAdapter(
            _tool_def(retry_policy=RetryPolicy(max_attempts=1, initial_delay_ms=0)),
            mcp_target=server,
        )

        result = await adapter.invoke("always_fails")

        assert not result.success
        assert result.error_type == "ToolExecutionError"

    @pytest.mark.asyncio
    async def test_protocol_error_mapped_to_connection_error(self):
        server = _make_test_server()
        adapter = MCPToolAdapter(
            _tool_def(retry_policy=RetryPolicy(max_attempts=1, initial_delay_ms=0)),
            mcp_target=server,
        )

        result = await adapter.invoke("protocol_error")

        assert not result.success
        assert result.error_type == "ToolConnectionError"

    @pytest.mark.asyncio
    async def test_retries_on_recoverable_tool_failure(self):
        server = MCPServer("RetryServer")
        call_count = {"n": 0}

        @server.tool()
        def eventually_succeeds() -> str:
            call_count["n"] += 1
            if call_count["n"] < 3:
                raise RuntimeError("not yet")
            return "ok"

        adapter = MCPToolAdapter(
            _tool_def(retry_policy=RetryPolicy(max_attempts=3, initial_delay_ms=0, jitter=False)),
            mcp_target=server,
        )

        result = await adapter.invoke("eventually_succeeds")

        assert result.success
        assert result.attempt_number == 3
        assert call_count["n"] == 3

    @pytest.mark.asyncio
    async def test_result_metadata_includes_tool_id_and_method(self):
        server = _make_test_server()
        adapter = MCPToolAdapter(_tool_def(), mcp_target=server)

        result = await adapter.invoke("add", a=5, b=7)

        assert result.metadata["tool_id"] == "mcp_test_tool"
        assert result.metadata["method"] == "add"
        assert result.metadata["adapter_type"] == "MCPToolAdapter"
