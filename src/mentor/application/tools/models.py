"""Tool layer data models (Pydantic)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Generic, Literal, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ToolCategory(str, Enum):
    """Categories of tools in the registry."""

    READ = "read"  # Read-only repository operations
    WRITE = "write"  # Code modification
    VCS = "vcs"  # Version control
    ANALYSIS = "analysis"  # Analysis & validation


T = TypeVar("T")


class RetryPolicy(BaseModel):
    """Exponential backoff retry configuration."""

    model_config = ConfigDict(frozen=True)

    max_attempts: int = Field(default=3, ge=1, le=10)
    initial_delay_ms: int = Field(default=100, ge=0)
    max_delay_ms: int = Field(default=30_000, ge=0)
    backoff_multiplier: float = Field(default=2.0, ge=1.0)
    jitter: bool = Field(default=True)


class CircuitBreakerConfig(BaseModel):
    """Circuit breaker configuration."""

    model_config = ConfigDict(frozen=True)

    failure_threshold: int = Field(default=5, ge=1, le=20)
    success_threshold: int = Field(default=2, ge=1, le=10)
    timeout_seconds: int = Field(default=60, ge=10)


class ToolDefinition(BaseModel):
    """Metadata about a tool."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    category: ToolCategory
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    adapter_type: Literal["local", "mcp"] = "local"
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    circuit_breaker_config: CircuitBreakerConfig = Field(
        default_factory=CircuitBreakerConfig
    )
    timeout_seconds: int = Field(default=30, ge=5, le=300)
    requires_approval: bool = Field(default=False)
    mcp_server_url: Optional[str] = Field(
        default=None,
        description=(
            "Streamable HTTP URL of the MCP server hosting this tool. "
            "Required when adapter_type is 'mcp'; unused for 'local' tools."
        ),
    )


class AgentToolPolicy(BaseModel):
    """What tools an agent can access."""

    model_config = ConfigDict(frozen=False)

    agent_id: str = Field(..., min_length=1, max_length=100)
    allowed_tools: list[str] = Field(default_factory=list)
    max_retries_override: dict[str, int] = Field(default_factory=dict)
    timeout_overrides: dict[str, int] = Field(default_factory=dict)

    def can_access_tool(self, tool_id: str) -> bool:
        """Check if agent can access this tool."""
        return tool_id in self.allowed_tools


class ToolResult(BaseModel, Generic[T]):
    """Standard result wrapper for all tool calls."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    success: bool
    value: Optional[Any] = None  # Output if success
    error: Optional[str] = None  # Error message if failed
    error_type: Optional[str] = None  # Error class name if failed
    duration_ms: int = Field(default=0, ge=0)
    attempt_number: int = Field(default=1, ge=1)
    retry_count: int = Field(default=0, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default="")  # ISO format timestamp


class ToolInvocationRequest(BaseModel):
    """Request to invoke a tool."""

    tool_id: str
    agent_id: str
    method_name: str = "invoke"
    kwargs: dict[str, Any] = Field(default_factory=dict)
    trace_id: UUID = Field(default_factory=lambda: UUID(int=0))


class ToolRegistryStats(BaseModel):
    """Statistics about tool registry usage."""

    total_tools: int = 0
    total_agents: int = 0
    total_invocations: int = 0
    successful_invocations: int = 0
    failed_invocations: int = 0
    success_rate: float = 0.0
    avg_duration_ms: float = 0.0
    tools_by_category: dict[str, int] = Field(default_factory=dict)
    agent_access_denied_count: dict[str, int] = Field(default_factory=dict)
