"""Tool layer exceptions and error types."""

from __future__ import annotations


class ToolError(Exception):
    """Base exception for all tool-related errors."""

    pass


class ToolAccessDenied(ToolError):
    """Agent does not have permission to access this tool."""

    def __init__(self, tool_id: str, agent_id: str) -> None:
        self.tool_id = tool_id
        self.agent_id = agent_id
        super().__init__(f"Agent '{agent_id}' denied access to tool '{tool_id}'")


class ToolNotFound(ToolError):
    """Requested tool is not registered in the registry."""

    def __init__(self, tool_id: str) -> None:
        self.tool_id = tool_id
        super().__init__(f"Tool '{tool_id}' not found in registry")


class ToolExecutionError(ToolError):
    """Tool execution failed with an error."""

    def __init__(self, tool_id: str, message: str) -> None:
        self.tool_id = tool_id
        self.message = message
        super().__init__(f"Tool '{tool_id}' execution failed: {message}")


class ToolTimeoutError(ToolError):
    """Tool execution timed out."""

    RECOVERABLE = True

    def __init__(self, tool_id: str, timeout_seconds: int) -> None:
        self.tool_id = tool_id
        self.timeout_seconds = timeout_seconds
        super().__init__(f"Tool '{tool_id}' timed out after {timeout_seconds}s")


class ToolConnectionError(ToolError):
    """Failed to connect to or communicate with tool."""

    RECOVERABLE = True

    def __init__(self, tool_id: str, message: str) -> None:
        self.tool_id = tool_id
        self.message = message
        super().__init__(f"Tool '{tool_id}' connection error: {message}")


class ToolPermissionError(ToolError):
    """Insufficient permissions to execute tool."""

    RECOVERABLE = False

    def __init__(self, tool_id: str, message: str) -> None:
        self.tool_id = tool_id
        self.message = message
        super().__init__(f"Tool '{tool_id}' permission error: {message}")


class ToolValidationError(ToolError):
    """Tool input validation failed."""

    RECOVERABLE = False

    def __init__(self, tool_id: str, message: str) -> None:
        self.tool_id = tool_id
        self.message = message
        super().__init__(f"Tool '{tool_id}' validation error: {message}")


class CircuitBreakerOpenError(ToolError):
    """Tool circuit breaker is open, rejecting requests."""

    RECOVERABLE = False

    def __init__(self, tool_id: str) -> None:
        self.tool_id = tool_id
        super().__init__(f"Tool '{tool_id}' circuit breaker is open")


class ToolMaxRetriesExceeded(ToolError):
    """Tool execution failed after max retries."""

    def __init__(self, tool_id: str, attempts: int) -> None:
        self.tool_id = tool_id
        self.attempts = attempts
        super().__init__(f"Tool '{tool_id}' failed after {attempts} attempts")


class ToolInvocationFailed(ToolError):
    """Generic tool invocation failure."""

    def __init__(self, tool_id: str, error: ToolError) -> None:
        self.tool_id = tool_id
        self.error = error
        super().__init__(f"Tool '{tool_id}' invocation failed: {error}")


class AgentPolicyNotFound(ToolError):
    """Agent policy is not defined in the registry."""

    def __init__(self, agent_id: str) -> None:
        self.agent_id = agent_id
        super().__init__(f"No policy defined for agent '{agent_id}'")


class InvalidToolDefinition(ToolError):
    """Tool definition is invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(f"Invalid tool definition: {message}")
