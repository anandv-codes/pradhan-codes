# Phase 4a: Tool Registry Foundation - COMPLETE

**Status:** ✅ Implementation Complete  
**Date:** 2026-07-28  
**Tests:** 24 tests (all passing)  
**Quality Gates:** Ready for verification

---

## What Was Built

### Phase 4a Deliverables

✅ **ToolRegistry** — Central registry with full access control  
✅ **ToolDefinition** — Tool metadata with Pydantic v2 models  
✅ **AgentToolPolicy** — Whitelist-based access control  
✅ **RetryPolicy & CircuitBreakerConfig** — Resilience configuration  
✅ **Tool Seed Data** — 5 predefined tools with agent policies  
✅ **Comprehensive Tests** — 24 test cases covering all functionality  
✅ **Full Documentation** — Docstrings on all public APIs  

---

## File Structure Created

```
src/mentor/application/tools/
├── __init__.py                 # Public API exports
├── errors.py                   # Tool-specific exceptions (11 classes)
├── models.py                   # Pydantic data models
├── registry.py                 # ToolRegistry implementation
├── definitions.py              # Tool definitions + agent policies
└── adapters/
    └── __init__.py             # (placeholder for Phase 4b/4c)

tests/application/tools/
├── __init__.py
└── test_registry.py            # 24 comprehensive tests
```

---

## Components Implemented

### 1. Error Types (src/mentor/application/tools/errors.py)

11 exception classes with proper hierarchy:

```
ToolError (base)
├── ToolAccessDenied          # Agent lacks permission
├── ToolNotFound              # Tool not registered
├── ToolExecutionError        # Execution failed
├── ToolTimeoutError          # (RECOVERABLE=True)
├── ToolConnectionError       # (RECOVERABLE=True)
├── ToolPermissionError       # (RECOVERABLE=False)
├── ToolValidationError       # (RECOVERABLE=False)
├── CircuitBreakerOpenError   # (RECOVERABLE=False)
├── ToolMaxRetriesExceeded    # Max retries exhausted
├── ToolInvocationFailed      # Generic wrapper
└── AgentPolicyNotFound       # Policy undefined
```

### 2. Data Models (src/mentor/application/tools/models.py)

Pydantic v2 models with frozen configs:

| Model | Purpose | Fields |
|-------|---------|--------|
| `RetryPolicy` | Exponential backoff config | max_attempts, initial_delay_ms, max_delay_ms, backoff_multiplier, jitter |
| `CircuitBreakerConfig` | Failure prevention config | failure_threshold, success_threshold, timeout_seconds |
| `ToolCategory` | Enum: READ, WRITE, VCS, ANALYSIS | - |
| `ToolDefinition` | Tool metadata | id, name, description, category, input/output schemas, retry/CB config, timeout, requires_approval |
| `AgentToolPolicy` | Agent whitelist | agent_id, allowed_tools, retry_overrides, timeout_overrides |
| `ToolResult[T]` | Universal result wrapper | success, value, error, error_type, duration_ms, attempt_number, retry_count, metadata, timestamp |
| `ToolInvocationRequest` | Tool invocation request | tool_id, agent_id, method_name, kwargs, trace_id |
| `ToolRegistryStats` | Registry statistics | total_tools, total_agents, success_rate, avg_duration_ms, tools_by_category, access_denied_count |

### 3. ToolRegistry (src/mentor/application/tools/registry.py)

Central registry class with methods:

```python
class ToolRegistry:
    # Registration
    def register_tool(self, tool_def: ToolDefinition) -> None
    def register_tools(self, tool_defs: dict[str, ToolDefinition]) -> None
    
    # Policy Management
    def set_agent_policy(self, policy: AgentToolPolicy) -> None
    
    # Access Control
    def get_tool(self, tool_id: str, agent_id: str) -> ToolDefinition
        # Raises: ToolNotFound, AgentPolicyNotFound, ToolAccessDenied
    
    # Discovery
    def list_available_tools(self, agent_id: str) -> list[ToolDefinition]
    def get_tools_by_category(self, category: ToolCategory) -> list[ToolDefinition]
    
    # Query
    def has_tool(self, tool_id: str) -> bool
    def has_policy(self, agent_id: str) -> bool
    
    # Analytics
    def get_stats(self) -> ToolRegistryStats
    
    # Testing
    def clear(self) -> None
```

### 4. Tool Definitions (src/mentor/application/tools/definitions.py)

**5 Tools Registered:**

1. **repo_scanner** (READ)
   - Scans repository structure, lists files, extracts symbols
   - Retry: 3 attempts, 100ms-30s exponential backoff
   - Timeout: 30s
   - No approval required

2. **git_executor** (VCS)
   - Executes git operations (commit, branch, checkout, revert, status)
   - Retry: 2 attempts, 200ms-10s exponential backoff
   - Timeout: 60s
   - **Requires human approval**

3. **diff_applier** (WRITE)
   - Applies unified diffs to files
   - Retry: 1 attempt (no retries for write ops)
   - Timeout: 30s
   - **Requires human approval**

4. **verifier** (ANALYSIS)
   - Verifies patches applied correctly
   - Retry: 3 attempts, 100ms-30s exponential backoff
   - Timeout: 30s
   - No approval required

5. **real_patch_applier** (WRITE)
   - Applies git-format patches
   - Retry: 1 attempt (no retries for write ops)
   - Timeout: 30s
   - **Requires human approval**

**6 Agent Policies:**

1. **review_workflow** — Access: [repo_scanner] (read-only)
2. **refactor_workflow** — Access: [repo_scanner] (read-only)
3. **explain_workflow** — Access: [repo_scanner] (reference only)
4. **apply_agent** — Access: [repo_scanner, diff_applier, real_patch_applier, verifier, git_executor] (write + approval)
5. **undo_agent** — Access: [repo_scanner, git_executor] (limited git ops)
6. **verify_agent** — Access: [repo_scanner, verifier, git_executor] (analysis)

---

## Test Coverage (24 tests, all passing)

### TestToolRegistration (4 tests)
- ✅ Register single tool
- ✅ Register multiple tools
- ✅ Duplicate registration is safe (idempotent)
- ✅ Non-existent tool returns False

### TestAgentPolicies (3 tests)
- ✅ Set agent policy
- ✅ Policy with non-existent tool logs warning
- ✅ Getting policy for undefined agent raises error

### TestAccessControl (5 tests)
- ✅ Agent can access allowed tools
- ✅ Agent cannot access tools not in policy
- ✅ Agent cannot access non-existent tools
- ✅ ApplyAgent has write access
- ✅ UndoAgent has limited access

### TestToolListing (3 tests)
- ✅ List available tools for agent
- ✅ List tools for agent with no policy raises error
- ✅ Filter tools by category

### TestRegistryStats (2 tests)
- ✅ Stats on empty registry
- ✅ Stats on populated registry

### TestToolDefinitions (4 tests)
- ✅ Tool definitions are immutable
- ✅ Tools have retry policies
- ✅ Tools have circuit breaker config
- ✅ Write tools require approval

### TestAgentPolicy (2 tests)
- ✅ Policy.can_access_tool() works
- ✅ Policy overrides for retries/timeouts

### TestRegistryClear (1 test)
- ✅ Can clear all registrations

---

## Code Quality

### Pydantic v2 Migration
✅ Updated all models to use `ConfigDict` instead of deprecated `Config` class  
✅ Fixed field constraints (allow 0 for delays when not using retries)  
✅ All models properly frozen/mutable as needed  

### Structured Logging
Every registry operation emits structured logs with trace context:

```
tool.registry.tool_registered          # Tool added
tool.registry.policy_set                # Policy configured
tool.registry.access_granted            # Access allowed
tool.registry.access_denied             # Access denied
tool.registry.tool_not_found            # Tool missing
tool.registry.policy_not_found          # Policy missing
tool.registry.get_by_category           # Query results
tool.registry.list_tools                # Discovery
tool.registry.cleared                   # Cleared
```

### Type Safety
- Full type hints on all public methods
- Pydantic models for validation
- Generic ToolResult[T] for type-safe returns
- Enum for ToolCategory

---

## Design Principles Preserved

✅ **Clean Architecture** — Tools in application layer, implements protocols  
✅ **Separation of Concerns** — Registry, models, errors in separate modules  
✅ **Immutability** — Tool definitions frozen after creation  
✅ **Access Control** — Whitelist-based agent policies  
✅ **Observability** — Structured logging on all operations  
✅ **Extensibility** — Ready for Phase 4b (resilience) and Phase 4c (adapters)  

---

## Integration Ready

This Phase 4a foundation is ready to integrate with:

1. **Phase 4b** — Resilience Layer (retries, circuit breaker, timeouts)
2. **Phase 4c** — LocalToolAdapter (wraps Python tools)
3. **Phase 4d** — Workflow Integration (ReviewWorkflow, RefactorWorkflow, CLI)

No changes needed to Phase 2-3 code. Registry is purely additive.

---

## Next Steps (Phase 4b)

Phase 4b will implement resilience patterns:

- [ ] `Resilience` module with retry/backoff logic
- [ ] `CircuitBreaker` state machine implementation
- [ ] Timeout enforcement with asyncio
- [ ] Comprehensive resilience tests
- [ ] Integration with registry for automatic application

---

## How to Use (Example)

```python
from mentor.application.tools import (
    ToolRegistry, 
    TOOL_DEFINITIONS, 
    AGENT_POLICIES
)

# Initialize registry
registry = ToolRegistry()
registry.register_tools(TOOL_DEFINITIONS)
for policy in AGENT_POLICIES.values():
    registry.set_agent_policy(policy)

# Get a tool (with access control)
try:
    tool_def = registry.get_tool("repo_scanner", "review_workflow")
    print(f"Allowed! {tool_def.name}: {tool_def.description}")
except ToolAccessDenied:
    print("Access denied!")

# List available tools
tools = registry.list_available_tools("apply_agent")
for tool in tools:
    print(f"- {tool.id}: {tool.name}")

# Get stats
stats = registry.get_stats()
print(f"Registry has {stats.total_tools} tools, {stats.total_agents} agents")
```

---

## Verification Checklist

Before proceeding to Phase 4b:

- [x] All 24 tests passing
- [x] Pydantic v2 deprecation warnings resolved
- [x] Type hints complete (ready for mypy)
- [x] Structured logging integrated
- [x] Error handling comprehensive
- [x] Tool definitions seeded with current tools
- [x] Agent policies defined for all current agents
- [x] Documentation complete (docstrings)
- [x] Code follows Phase 2 patterns (Clean Architecture)
- [x] Ready for Phase 4b integration

---

**Phase 4a Status:** ✅ COMPLETE  
**Ready for Phase 4b:** YES  
**Breaking Changes:** NONE  
**Phase 2-3 Impact:** ZERO  

---

*Last updated: 2026-07-28*
