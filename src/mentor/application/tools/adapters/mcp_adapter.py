"""MCPToolAdapter: bridges remote MCP-server tools into the tool registry.

Uses the official `mcp` Python SDK (v2, Streamable HTTP transport). Applies
the exact same resilience stack (circuit breaker, retry, timeout) as
`LocalToolAdapter` via the shared `ToolAdapter` base class -
`_execute_resilient` doesn't know or care whether the wrapped call is a local
Python method or a remote MCP tool invocation.

DESIGN NOTES (deliberate scope decisions - revisit if these stop holding):

- Fresh connection per attempt: every call to `invoke()`, and every retry
  attempt within it, opens a brand-new `mcp.Client` connection rather than
  pooling/reusing one across retries. This trades a little connection
  overhead for correctness - a retry never inherits a half-broken connection
  from the attempt that just failed. No pooling has been added since there's
  no evidence yet that reconnect cost is a real bottleneck (YAGNI).

- Error classification is intentionally coarse: only `mcp.MCPError` (the
  SDK's protocol/connection-level exception) is caught and mapped explicitly,
  to `ToolConnectionError` (marked RECOVERABLE). Any other exception (e.g. a
  transport-level `httpx2` exception) is left to `FailureClassifier`'s
  default-recoverable fallback rather than being individually caught and
  wrapped - `httpx2` is an internal detail of the `mcp` package, not a public
  contract worth coupling to for a friendlier error message alone. Retries
  still happen correctly either way; only the reported `error_type` string is
  less precise for unmapped exception types.

- No ContextBundle plumbing here, and none is planned for this adapter type
  by default: per the Option A decision (see `application/context/__init__.py`
  and repo memory), context is a per-tool decision, not a shared ABC concern.
  A future MCP tool that behaves like a reasoning agent rather than a dumb
  executor could have a subclass or wrapper serialize a `ContextBundle` into
  its call arguments - that's additive, not a change to this class.
"""

from __future__ import annotations

from typing import Any

import structlog
from mcp import Client, MCPError

from mentor.application.tools.adapters.base import ToolAdapter
from mentor.application.tools.errors import InvalidToolDefinition, ToolConnectionError, ToolExecutionError
from mentor.application.tools.models import ToolDefinition, ToolResult

logger = structlog.get_logger(__name__)


class MCPToolAdapter(ToolAdapter):
    """Adapter that wraps a tool exposed by a remote (or in-memory) MCP server."""

    def __init__(self, tool_def: ToolDefinition, mcp_target: Any | None = None):
        """
        Args:
            tool_def: ToolDefinition; `tool_def.mcp_server_url` is used as the
                connection target unless `mcp_target` overrides it.
            mcp_target: Explicit connection target for `mcp.Client` - a
                Streamable HTTP URL string, an in-memory `MCPServer` instance,
                or any transport `mcp.Client` accepts. Tests pass an
                in-memory `MCPServer` here so no real network call is made.
                Defaults to `tool_def.mcp_server_url` when omitted.

        Raises:
            InvalidToolDefinition: if neither `mcp_target` nor
                `tool_def.mcp_server_url` is set.
        """
        super().__init__(tool_def)

        target = mcp_target if mcp_target is not None else tool_def.mcp_server_url
        if target is None:
            raise InvalidToolDefinition(
                f"Tool '{tool_def.id}' has adapter_type='mcp' but no mcp_server_url "
                "was set and no mcp_target override was provided"
            )
        self._target = target

    async def invoke(self, method_name: str, **kwargs) -> ToolResult:
        """
        Invoke the remote MCP tool named `method_name` with `kwargs` as its
        arguments, applying the shared resilience stack.
        """
        logger.info(
            "mcp_tool.invoke.start",
            tool_id=self.tool_def.id,
            method=method_name,
        )

        async def call_tool() -> Any:
            try:
                async with Client(self._target) as client:
                    result = await client.call_tool(method_name, kwargs)
            except MCPError as e:
                raise ToolConnectionError(self.tool_def.id, str(e)) from e

            if getattr(result, "is_error", False):
                raise ToolExecutionError(
                    self.tool_def.id,
                    self._extract_text(result) or "MCP tool returned an error result",
                )

            return self._extract_value(result)

        result = await self._execute_resilient(call_tool, method_name)

        if result.success:
            logger.info(
                "mcp_tool.invoke.success",
                tool_id=self.tool_def.id,
                method=method_name,
                duration_ms=result.duration_ms,
            )
        else:
            logger.error(
                "mcp_tool.invoke.failure",
                tool_id=self.tool_def.id,
                method=method_name,
                error=result.error,
                error_type=result.error_type,
            )

        return result

    @staticmethod
    def _extract_value(result: Any) -> Any:
        """Prefer structured content; fall back to concatenated text content."""
        structured = getattr(result, "structured_content", None)
        if structured is not None:
            return structured
        return MCPToolAdapter._extract_text(result)

    @staticmethod
    def _extract_text(result: Any) -> str | None:
        content = getattr(result, "content", None) or []
        texts = [block.text for block in content if getattr(block, "type", None) == "text"]
        return "\n".join(texts) if texts else None
