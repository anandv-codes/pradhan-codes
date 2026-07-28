"""Local tool adapter wrapping Python tools with resilience."""

import asyncio
import inspect
from typing import Any, Optional

import structlog

from mentor.application.tools.models import ToolDefinition, ToolResult
from mentor.application.tools.adapters.base import ToolAdapter

logger = structlog.get_logger(__name__)


class LocalToolAdapter(ToolAdapter):
    """
    Adapter that wraps local Python tools with resilience patterns.

    Supports both sync and async methods on wrapped tools.
    """

    def __init__(self, tool_def: ToolDefinition, tool_instance: Any):
        """
        Initialize local tool adapter.

        Args:
            tool_def: ToolDefinition with configuration
            tool_instance: Instance of tool to wrap (e.g., RepositoryScanner)
        """
        super().__init__(tool_def)
        self.tool_instance = tool_instance

    async def invoke(
        self,
        method_name: str,
        **kwargs,
    ) -> ToolResult:
        """
        Invoke method on wrapped tool with resilience patterns.

        Args:
            method_name: Name of method to call on tool
            **kwargs: Arguments to pass to method

        Returns:
            ToolResult with execution metadata
        """
        # Get method from tool instance
        if not hasattr(self.tool_instance, method_name):
            return ToolResult(
                success=False,
                value=None,
                error=f"Tool has no method '{method_name}'",
                error_type="method_not_found",
                duration_ms=0,
                attempt_number=1,
                retry_count=0,
                metadata={
                    "tool_id": self.tool_def.id,
                    "method": method_name,
                    "reason": "method_not_found",
                },
            )

        method = getattr(self.tool_instance, method_name)

        if not callable(method):
            return ToolResult(
                success=False,
                value=None,
                error=f"'{method_name}' is not callable",
                attempt_number=1,
                retry_count=0,
                metadata={
                    "tool_id": self.tool_def.id,
                    "method": method_name,
                    "reason": "not_callable",
                },
            )

        logger.info(
            "local_tool.invoke.start",
            tool_id=self.tool_def.id,
            method=method_name,
            kwargs_keys=list(kwargs.keys()),
        )

        # Create coroutine factory that creates fresh coroutine each call
        def make_coro():
            if inspect.iscoroutinefunction(method):
                # Method is already async
                return method(**kwargs)
            else:
                # Method is sync, run in executor to avoid blocking
                loop = asyncio.get_event_loop()
                return loop.run_in_executor(None, lambda: method(**kwargs))

        # Execute with resilience patterns
        result = await self._execute_resilient(
            make_coro,
            method_name,
        )

        if result.success:
            logger.info(
                "local_tool.invoke.success",
                tool_id=self.tool_def.id,
                method=method_name,
                duration_ms=result.duration_ms,
            )
        else:
            logger.error(
                "local_tool.invoke.failure",
                tool_id=self.tool_def.id,
                method=method_name,
                error=result.error,
                error_type=result.error_type,
                duration_ms=result.duration_ms,
            )

        return result


class LocalToolRegistry:
    """
    Registry of local tools wrapped with LocalToolAdapter.

    Manages tool instances and adapters.
    """

    def __init__(self):
        """Initialize local tool registry."""
        self._tools: dict[str, LocalToolAdapter] = {}
        self._instances: dict[str, Any] = {}

    def register_tool(
        self,
        tool_def: ToolDefinition,
        tool_instance: Any,
    ) -> None:
        """
        Register a local tool with its adapter.

        Args:
            tool_def: ToolDefinition configuration
            tool_instance: Instance of tool to register
        """
        if tool_def.id in self._tools:
            logger.warning(
                "local_tool_registry.tool_already_registered",
                tool_id=tool_def.id,
            )
            return

        adapter = LocalToolAdapter(tool_def, tool_instance)
        self._tools[tool_def.id] = adapter
        self._instances[tool_def.id] = tool_instance

        logger.info(
            "local_tool_registry.tool_registered",
            tool_id=tool_def.id,
            tool_type=type(tool_instance).__name__,
        )

    def register_tools(
        self,
        tools: dict[str, tuple[ToolDefinition, Any]],
    ) -> None:
        """
        Register multiple local tools.

        Args:
            tools: Dict mapping tool_id to (ToolDefinition, instance) tuple
        """
        for tool_id, (tool_def, instance) in tools.items():
            self.register_tool(tool_def, instance)

    def get_adapter(self, tool_id: str) -> Optional[LocalToolAdapter]:
        """
        Get adapter for tool.

        Args:
            tool_id: ID of tool

        Returns:
            LocalToolAdapter or None if not found
        """
        return self._tools.get(tool_id)

    def get_instance(self, tool_id: str) -> Optional[Any]:
        """
        Get original tool instance.

        Args:
            tool_id: ID of tool

        Returns:
            Tool instance or None if not found
        """
        return self._instances.get(tool_id)

    def has_tool(self, tool_id: str) -> bool:
        """Check if tool is registered."""
        return tool_id in self._tools

    def list_tools(self) -> list[str]:
        """List all registered tool IDs."""
        return list(self._tools.keys())

    def clear(self) -> None:
        """Clear all registered tools (for testing)."""
        self._tools.clear()
        self._instances.clear()
        logger.debug("local_tool_registry.cleared")
