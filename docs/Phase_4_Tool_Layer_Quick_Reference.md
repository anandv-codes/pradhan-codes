# Phase 4: Tool Layer - Quick Reference Guide

> Companion to Phase_4_Tool_Layer_Architecture.md
> For quick navigation and implementation checklist

---

## Architecture at a Glance

```
┌─────────────────────────────────────────────────────────┐
│                  Tool Registry (Central)                │
│                                                         │
│  • Maintains tool definitions & metadata               │
│  • Enforces agent access policies (whitelist)          │
│  • Routes tool calls through adapters                  │
│  • Applies resilience (retry, circuit breaker)         │
└─────────────────────────────────────────────────────────┘
                            │
            ┌───────────────┼───────────────┐
            │               │               │
    ┌───────▼────────┐  ┌───▼───────┐  ┌───▼───────────┐
    │ LocalToolAdpt. │  │ MCPAdpt.   │  │ (Future Adpt.)│
    │                │  │ (Phase 5)  │  │               │
    │ • Repo Scanner │  │ • Git Tool │  │ • Custom Tools│
    │ • Git Executor │  │ • More...  │  │               │
    │ • Diff Applier │  │            │  │               │
    │ • Verifier     │  └────────────┘  └───────────────┘
    └────────────────┘
            │
    ┌───────▼──────────────────────┐
    │ Resilience Layer (Per Adapter)│
    │                              │
    │ • Retry (exponential backoff)│
    │ • Circuit Breaker           │
    │ • Timeout enforcement       │
    │ • Structured logging        │
    └──────────────────────────────┘
```

---

## Phases & Milestones

### ✅ Phase 2-3: Complete
- Session persistence
- Task tracking
- Workflow extraction
- Structured logging
- Prompt externalization

### 🔄 Phase 4: Tool Layer (Proposed)

| Phase | Timeline | Deliverables | Status |
|-------|----------|--------------|--------|
| 4a | Week 1-2 | Tool Registry, Definitions, Access Control | 📋 Design Complete |
| 4b | Week 2-3 | Resilience (retry, circuit breaker, logging) | 📋 Design Complete |
| 4c | Week 3 | LocalToolAdapter, Async migration | 📋 Ready for Build |
| 4d | Week 4 | Workflow integration, E2E tests | 📋 Ready for Build |

### 📅 Phase 5+: MCP & Advanced
- MCPToolAdapter implementation
- Tool versioning
- Advanced access control (roles)
- Tool marketplace/discovery

---

## Key Design Decisions

| Decision | Rationale | Alternative Considered |
|----------|-----------|------------------------|
| **Separate adapters (Local + MCP)** | Keeps concerns isolated, both can fail independently | Single unified adapter (harder to maintain) |
| **Agent-scoped access control** | Prevents agents from calling unauthorized tools | Global access (less secure, harder to debug) |
| **Exponential backoff with jitter** | Avoids thundering herd, works well for transient failures | Linear backoff (less effective), no retries (brittl) |
| **Circuit breaker pattern** | Prevents cascading failures when tool is down | Retry forever (hangs application) |
| **ToolResult[T] wrapper** | Consistent error handling across all tools | Exceptions (harder to handle uniformly) |
| **Structured logging with trace_id** | Full observability, debugging distributed failures | Text logs (poor searchability) |

---

## Agent Access Matrix (Quick Ref)

```
Agent                 | Repo | Git | Diff | Verify | Lint | Analyze
                      |Scan | Ops | Apply|        | Run  | (Proposed)
──────────────────────┼──────┼─────┼──────┼────────┼──────┼──────────
ReviewWorkflow        | ✅   | ❌  | ❌   | ❌     | ❌   | ❌
RefactorWorkflow      | ✅   | ❌  | ❌   | ❌     | ❌   | ❌
ExplainWorkflow       | ✅*  | ❌  | ❌   | ❌     | ❌   | ❌
──────────────────────┼──────┼─────┼──────┼────────┼──────┼──────────
ApplyAgent            | ✅   | ✅† | ✅†  | ✅     | ❌   | ❌
UndoAgent             | ✅   | ✅† | ❌   | ❌     | ❌   | ❌
VerifyAgent           | ✅   | ✅  | ❌   | ✅     | ✅   | ✅

* Reference only (no tool calls)
† Requires human approval
```

---

## Resilience Patterns at a Glance

### 1. Exponential Backoff

```
Initial delay: 100ms
Multiplier: 2x
Max delay: 30s
Jitter: ±20%

Attempt 1: Instant fail
Attempt 2: 80-120ms wait
Attempt 3: 160-240ms wait
Attempt 4: 320-480ms wait (capped at 30s)
```

### 2. Circuit Breaker States

```
CLOSED (normal)      → 5 failures → OPEN (fail-fast)
                     ← 60s pass   ← HALF_OPEN (test)
                     → 2 success → CLOSED
```

### 3. Error Classification

| Error | Recoverable | Action |
|-------|-------------|--------|
| Timeout | ✅ Yes | Retry with backoff |
| Connection Error | ✅ Yes | Retry with backoff |
| Permission Denied | ❌ No | Fail fast |
| Invalid Input | ❌ No | Fail fast, log |
| Circuit Breaker Open | ❌ No | Fail fast, retry later |

---

## Implementation Checklist

### Phase 4a: Registry Foundation

```python
# Files to create
src/mentor/application/tools/
├── __init__.py
├── registry.py              # ToolRegistry class
├── definitions.py           # Tool seed data + schemas
├── errors.py                # Tool-specific exceptions
├── models.py                # ToolDefinition, AgentToolPolicy
└── tests/
    └── test_registry.py
```

**Key Classes:**
- `ToolRegistry` — Main registry
- `ToolDefinition` — Tool metadata
- `AgentToolPolicy` — Access control
- `ToolResult[T]` — Result wrapper
- Tool errors: `ToolAccessDenied`, `ToolExecutionError`, etc.

**Testing:**
- [ ] Registry registration/lookup
- [ ] Access control enforcement
- [ ] Agent policy validation

---

### Phase 4b: Resilience Layer

```python
# Files to create/modify
src/mentor/application/tools/
├── resilience.py            # RetryPolicy, CircuitBreaker
├── adapters/
│   └── __init__.py
└── tests/
    ├── test_resilience.py
    └── test_retry_logic.py
```

**Key Classes:**
- `RetryPolicy` — Backoff configuration
- `CircuitBreaker` — Failure prevention
- Logging integration (structlog correlation)

**Testing:**
- [ ] Exponential backoff calculation
- [ ] Circuit breaker state transitions
- [ ] Retry exhaustion handling
- [ ] Timeout enforcement

---

### Phase 4c: Local Adapter

```python
# Files to create/modify
src/mentor/application/tools/adapters/
├── local_adapter.py         # LocalToolAdapter class
└── tests/
    └── test_local_adapter.py

# Files to modify (async migration)
src/mentor/execution/
├── repo_scanner.py          # Add async methods
├── git_executor.py          # Add async methods
├── diff_applier.py          # Add async methods
└── verifier.py              # Add async methods
```

**Key Changes:**
- Make execution tools async-compatible
- Wrap with LocalToolAdapter
- Integrate with registry
- Full error handling

**Testing:**
- [ ] Tool invocation with retries
- [ ] Circuit breaker activation
- [ ] Timeout handling
- [ ] Async/await semantics

---

### Phase 4d: Workflow Integration

```python
# Files to modify
src/mentor/application/
├── workflows/
│   ├── review_workflow.py   # Use registry
│   ├── explain_workflow.py  # Use registry
│   └── refactor_workflow.py # Use registry
├── orchestrator/
│   └── orchestrator.py      # Pass registry to workflows
└── __init__.py              # Export registry

src/mentor/presentation/
└── cli.py                   # Use registry for apply/undo

# Tests to update
tests/application/
├── test_*_workflow.py       # Mock registry
└── test_e2e.py              # Real registry
```

**Key Changes:**
- Inject registry into workflows
- Update workflow signatures to async
- CLI commands use registry
- Update E2E tests

**Testing:**
- [ ] Workflow with registry integration
- [ ] CLI apply/undo using tools
- [ ] End-to-end with mocked tools
- [ ] Full success/failure paths

---

## File Structure After Phase 4

```
src/mentor/
├── application/
│   ├── tools/                          # NEW: Tool layer
│   │   ├── __init__.py
│   │   ├── registry.py                 # ToolRegistry
│   │   ├── definitions.py              # Tool metadata
│   │   ├── models.py                   # Pydantic models
│   │   ├── errors.py                   # Tool exceptions
│   │   ├── resilience.py               # Retry, circuit breaker
│   │   ├── adapters/
│   │   │   ├── __init__.py
│   │   │   ├── base.py                 # ToolAdapter ABC
│   │   │   ├── local_adapter.py        # LocalToolAdapter
│   │   │   └── (mcp_adapter.py)        # Phase 5
│   │   └── tests/
│   │       ├── test_registry.py
│   │       ├── test_resilience.py
│   │       ├── test_local_adapter.py
│   │       └── test_agent_policies.py
│   │
│   ├── workflows/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── review_workflow.py          # Updated: use registry
│   │   ├── explain_workflow.py         # Updated: use registry
│   │   └── refactor_workflow.py        # Updated: use registry
│   │
│   └── orchestrator/
│       └── orchestrator.py             # Updated: pass registry
│
├── execution/                          # Unchanged, just async-ified
│   ├── repo_scanner.py
│   ├── git_executor.py
│   ├── diff_applier.py
│   ├── verifier.py
│   └── ...
│
└── presentation/
    └── cli.py                          # Updated: use registry
```

---

## Testing Strategy Summary

### Unit Tests (Per Component)

```
Test Registry
├── Registration
├── Lookup
├── Access Control
└── Policy Validation

Test Resilience
├── Retry Logic
├── Backoff Calculation
├── Circuit Breaker States
└── Timeout Handling

Test LocalAdapter
├── Invocation with Retries
├── Error Handling
└── Logging
```

### Integration Tests

```
Test Workflows
├── ReviewWorkflow + Registry
├── RefactorWorkflow + Registry
└── ExplainWorkflow + Registry

Test CLI
├── apply command with registry
├── undo command with registry
└── Full end-to-end
```

---

## Observability Checklist

### Logging Events (structlog with trace_id)

```
✅ tool.registry.created
✅ tool.registry.tool_registered
✅ tool.registry.access_check
✅ tool.registry.access_denied
✅ tool.adapter.invoke_start
✅ tool.adapter.invoke_success
✅ tool.adapter.invoke_error
✅ tool.adapter.retry_attempt
✅ tool.circuit_breaker.state_change
✅ tool.timeout (explicit)
```

### Metrics to Collect

```
Per Tool:
  ✅ invocation_count (counter)
  ✅ success_rate (gauge 0-100%)
  ✅ avg_duration_ms (histogram)
  ✅ retry_count (histogram)
  ✅ circuit_breaker_trips (counter)

Per Agent:
  ✅ tools_invoked (set)
  ✅ access_denied_count (counter)

Error Types:
  ✅ timeout_errors
  ✅ connection_errors
  ✅ validation_errors
  ✅ circuit_breaker_opens
```

---

## Known Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| Tool hangs indefinitely | Application freezes | Timeout + circuit breaker |
| Cascading failures | System becomes unreliable | Circuit breaker pattern |
| Lost error context | Hard to debug | ToolResult wrapper + logging |
| Agent calls unauthorized tool | Security breach | Access control in registry |
| Async/await issues | Subtle race conditions | Comprehensive async tests |
| Tool version mismatch | Incompatible responses | Tool versioning (Phase 5) |

---

## Success Criteria (Phase 4 Complete)

✅ All tools accessible via registry (no direct instantiation)  
✅ All tool calls have retry + backoff logic  
✅ Circuit breaker prevents cascading failures  
✅ Agent access policies enforced consistently  
✅ Structured logging with trace_id on all invocations  
✅ Zero breaking changes to Phase 2 work (workflows, logging, prompts)  
✅ All existing tests still pass (48+ tests)  
✅ 10+ new tests for tool layer  
✅ E2E test with full tool stack  
✅ Documentation complete (architecture + runbook)

---

## Quick Command Reference

```bash
# Run only tool layer tests
pytest tests/application/tools/ -v

# Run integration tests (tools + workflows)
pytest tests/application/test_*_workflow.py -v

# Type check the tools module
mypy src/mentor/application/tools/

# Run all Phase 4 tests + Phase 1-3
pytest -v
```

---

## Quick Links

- **Full Architecture:** `docs/Phase_4_Tool_Layer_Architecture.md`
- **Engineering Handbook:** `docs/engineering/engineering-handbook.md`
- **Current Code:** `src/mentor/execution/`
- **Execution Interfaces:** `src/mentor/execution/interfaces.py`
- **Test Examples:** `tests/application/test_diff_applier.py`

---

**Version:** 1.0  
**Last Updated:** 2026-07-28  
**Next Step:** Begin Phase 4a implementation
