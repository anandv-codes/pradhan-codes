"""Tool layer module.

Provides centralized tool registry with access control and policies.
"""

from mentor.application.tools.errors import (
    AgentPolicyNotFound,
    CircuitBreakerOpenError,
    InvalidToolDefinition,
    ToolAccessDenied,
    ToolConnectionError,
    ToolError,
    ToolExecutionError,
    ToolInvocationFailed,
    ToolMaxRetriesExceeded,
    ToolNotFound,
    ToolPermissionError,
    ToolTimeoutError,
    ToolValidationError,
)
from mentor.application.tools.models import (
    AgentToolPolicy,
    CircuitBreakerConfig,
    RetryPolicy,
    ToolCategory,
    ToolDefinition,
    ToolInvocationRequest,
    ToolRegistryStats,
    ToolResult,
)
from mentor.application.tools.registry import ToolRegistry
from mentor.application.tools.adapters.local import LocalToolAdapter, LocalToolRegistry

# NOTE: MCPToolAdapter is intentionally NOT imported here - it depends on the
# optional `mcp` package, and this module runs on every import of
# `mentor.application.tools.*`. Import it directly when needed:
#   from mentor.application.tools.adapters.mcp_adapter import MCPToolAdapter

__all__ = [
    # Errors
    "ToolError",
    "ToolAccessDenied",
    "ToolNotFound",
    "ToolExecutionError",
    "ToolTimeoutError",
    "ToolConnectionError",
    "ToolPermissionError",
    "ToolValidationError",
    "CircuitBreakerOpenError",
    "ToolMaxRetriesExceeded",
    "ToolInvocationFailed",
    "AgentPolicyNotFound",
    "InvalidToolDefinition",
    # Models
    "ToolCategory",
    "RetryPolicy",
    "CircuitBreakerConfig",
    "ToolDefinition",
    "AgentToolPolicy",
    "ToolResult",
    "ToolInvocationRequest",
    "ToolRegistryStats",
    # Registry
    "ToolRegistry",
    # Adapters
    "LocalToolAdapter",
    "LocalToolRegistry",
]
