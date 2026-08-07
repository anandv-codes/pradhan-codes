# Phase 4: Tool Layer Architecture & Integration Strategy

**Status:** Architectural Planning Document  
**Date:** 2026-07-28  
**Purpose:** Define tool layer design for local + MCP integration with agent-scoped access control  

---

## Executive Summary

This document describes the architectural strategy for evolving from inline tool usage (current state) to a **managed tool layer** with:

1. **Unified Tool Registry** — Central registry mapping tool capabilities to implementations
2. **Agent-Scoped Access Control** — Each agent has whitelist of available tools
3. **Dual Adapters** — Separate adapters for local tools and MCP-compatible tools
4. **Resilience Built-In** — Exponential backoff, retries, circuit breakers, failure cascades
5. **MCP-Ready** — Architecture supports future MCP server integration without refactoring

This approach **preserves Phase 2 work** (workflows, logging, prompts) while adding production-grade tool orchestration for Phase 4+.

---

## Part 1: Current State Analysis

### Current Tool Landscape

**Execution Layer Tools** (`src/mentor/execution/`):

| Tool | Purpose | Agent Access | MCP Candidate |
|------|---------|--------------|---------------|
| `RepositoryScanner` | Scan repo structure, files, symbols | ReviewWorkflow, RefactorWorkflow | ✅ Yes (file operations) |
| `GitExecutor` | Git operations (commit, branch, checkout, revert) | CLI apply/undo commands | ✅ Yes (git protocol) |
| `DiffApplier` | Apply unified diffs to files | apply command | ✅ Yes (diff/patch) |
| `RealPatchApplier` | Wrapper for patch application | apply command | ✅ Yes |
| `Verifier` | Verify patch applied correctly | DiffApplier dependency | ⚠️ Partial |

**Reasoning Agents** (`src/mentor/application/reasoning/`):

| Agent | Role | Current Tools | Proposed Tools |
|-------|------|----------------|-----------------|
| `ArchitectureReviewer` | Analyze system architecture | None (LLM-only) | RepositoryScanner (read-only) |
| `CodeReviewer` | Code quality analysis | None (LLM-only) | RepositoryScanner (read-only) |
| `ConceptTeacher` | Educational explanations | None (LLM-only) | RepositoryKnowledge (reference) |
| `RefactoringPlanner` | Propose safe refactors | None (LLM-only) | RepositoryScanner, ASTAnalyzer (proposed) |

**Current Tool Usage Pattern:**

```
Workflow Layer
    │
    ├── ReviewWorkflow
    │   └─► RepositoryScanner.scan() [DIRECT]
    │       ArchitectureReviewer.run(context) [LLM-ONLY]
    │       CodeReviewer.run(context) [LLM-ONLY]
    │       ConceptTeacher.run(context, topic) [LLM-ONLY]
    │
    ├── ExplainWorkflow
    │   └─► ConceptTeacher.run(context, symbol) [LLM-ONLY]
    │
    └── RefactorWorkflow
        └─► RepositoryScanner.scan() [DIRECT]
            RefactoringPlanner.run(context, target) [LLM-ONLY]

CLI apply/undo
    │
    ├── GitExecutor() [DIRECT]
    ├── DiffApplier() [DIRECT]
    ├── RealPatchApplier() [DIRECT]
    └── Verifier() [DIRECT]
```

**Issues with Current Approach:**

1. ❌ **No access control** — Workflows directly instantiate tools, no scoping
2. ❌ **No centralized registry** — Tools scattered, hard to discover or replace
3. ❌ **No resilience** — No retries, backoff, or failure handling built-in
4. ❌ **Not MCP-ready** — Tools are Python-only, can't be accessed from external processes
5. ❌ **LLM-tool gap** — Reasoning agents can't call tools, only LLM can reason
6. ❌ **No observability** — Tool invocations not logged/traced consistently

---

## Part 2: Proposed Tool Layer Architecture

### 2.1 Tool Categories & Responsibilities

#### Category A: Read-Only Repository Intelligence
- **RepositoryScanner** — List files, extract structure, build symbol index
- **ASTAnalyzer** (new) — Parse Python AST, extract classes/functions, detect patterns
- **ImportAnalyzer** (new) — Build import/dependency graphs
- **DependencyGraphBuilder** (new) — Analyze package dependencies

**Access Scope:** ReviewWorkflow, RefactorWorkflow, ExplainWorkflow (read-only)

#### Category B: Code Modification
- **DiffApplier** — Apply unified diffs to files
- **RealPatchApplier** — Apply git-format patches
- **Verifier** — Verify patches applied correctly
- **ASTRefactorer** (proposed) — Direct AST-based code transformation

**Access Scope:** CLI apply command only (human approval required)

#### Category C: Version Control
- **GitExecutor** — Git operations (commit, branch, checkout, revert)
- **GitHistoryAnalyzer** (new) — Analyze git blame, history, authorship

**Access Scope:** CLI apply/undo commands (human approval required)

#### Category D: Analysis & Validation
- **LintRunner** (proposed) — Run linters, return issues
- **TestRunner** (proposed) — Run tests, return results
- **TypeChecker** (proposed) — Run mypy/pyright, return type errors

**Access Scope:** ReviewWorkflow (analysis only), VerificationWorkflow (validation)

---

### 2.2 Tool Registry Design

```python
# CONCEPTUAL ARCHITECTURE

class ToolRegistry:
    """Central registry of available tools, their definitions, and access policies."""
    
    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}
        self._agent_policies: dict[str, AgentToolPolicy] = {}
    
    def register_tool(self, tool_def: ToolDefinition) -> None:
        """Register a tool (local or MCP) with metadata and capabilities."""
        
    def get_tool(self, tool_id: str, requester: AgentIdentity) -> ToolInstance:
        """Get tool instance if agent has permission, else raise ToolAccessDenied."""
        
    def list_available_tools(self, agent_id: str) -> list[ToolDefinition]:
        """List tools available to specific agent."""
        
    def set_agent_policy(self, agent_id: str, policy: AgentToolPolicy) -> None:
        """Set what tools an agent can access."""

class ToolDefinition:
    """Metadata about a tool."""
    id: str                              # "repo_scanner", "git_executor", "diff_applier"
    name: str                            # Human-readable name
    description: str                     # What it does
    category: ToolCategory               # "read", "write", "analysis", "vcs"
    input_schema: dict                   # JSON schema for inputs
    output_schema: dict                  # JSON schema for outputs
    adapter_type: str                    # "local" | "mcp"
    retry_policy: RetryPolicy            # Backoff, max attempts
    timeout_seconds: int
    requires_approval: bool              # Does tool need human approval before use?

class AgentToolPolicy:
    """What tools an agent can access."""
    agent_id: str
    allowed_tools: list[str]             # Whitelist of tool IDs
    max_retries_override: dict[str, int] # Override per-tool retries
    timeout_overrides: dict[str, int]    # Override per-tool timeouts
    
class RetryPolicy:
    """Exponential backoff retry configuration."""
    max_attempts: int = 3
    initial_delay_ms: int = 100
    max_delay_ms: int = 30_000
    backoff_multiplier: float = 2.0
    jitter: bool = True
    
class CircuitBreaker:
    """Prevent cascading failures from repeated tool invocations."""
    failure_threshold: int = 5          # N failures trigger open
    success_threshold: int = 2          # N successes trigger closed (from half-open)
    timeout_seconds: int = 60           # Half-open duration
    state: Literal["open", "half_open", "closed"] = "closed"

class ToolResult[T]:
    """Standard result wrapper for all tool calls."""
    success: bool
    value: T | None                     # Output if success
    error: ToolError | None             # Error details if failed
    duration_ms: int
    attempt_number: int
    retry_count: int
    metadata: dict                       # Tool-specific metadata
```

---

### 2.3 Agent-Tool Access Model

#### Agent Definitions

```
ReasoningAgents (Read-Only):
├─ ArchitectureReviewer
│  └─ Allowed: [RepositoryScanner, ImportAnalyzer]
│
├─ CodeReviewer
│  └─ Allowed: [RepositoryScanner, ASTAnalyzer, LintRunner]
│
├─ RefactoringPlanner
│  └─ Allowed: [RepositoryScanner, ASTAnalyzer, ImportAnalyzer]
│
└─ ConceptTeacher
   └─ Allowed: [RepositoryKnowledge-reference]

ExecutionAgents (Modification + Human Approval):
├─ ApplyAgent
│  └─ Allowed: [DiffApplier, RealPatchApplier, Verifier, GitExecutor]
│
└─ UndoAgent
   └─ Allowed: [GitExecutor (revert only)]

ValidationAgents:
├─ VerificationAgent
│  └─ Allowed: [TestRunner, TypeChecker, Verifier, GitExecutor (status)]
│
└─ LintValidationAgent
   └─ Allowed: [LintRunner, TypeChecker]
```

#### Access Control Rules

```python
# Scoping Example

class ApplyAgent:
    """Applies human-approved patches to repository."""
    
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.agent_id = "apply_agent"
    
    def apply_patch(self, patch: PatchProposal) -> ToolResult[VerificationResult]:
        """Apply patch with retries and verification."""
        
        # 1. Check access
        if "diff_applier" not in self.registry.list_available_tools(self.agent_id):
            raise ToolAccessDenied(tool="diff_applier", agent=self.agent_id)
        
        # 2. Get tool with access control
        diff_applier = self.registry.get_tool("diff_applier", self.agent_id)
        
        # 3. Call with resilience
        result = diff_applier.apply(
            repo_path=patch.repo_path,
            diff_text=patch.changes,
            dry_run=False,
            # Retry policy auto-applied by registry
        )
        
        # 4. Check result
        if not result.success:
            raise ToolExecutionFailed(tool="diff_applier", error=result.error)
        
        return result
```

---

### 2.4 Dual Adapter Pattern

#### Adapter A: LocalToolAdapter

```python
class LocalToolAdapter:
    """Wraps local Python tools with resilience + logging."""
    
    def __init__(self, tool: Any, tool_def: ToolDefinition):
        self.tool = tool
        self.tool_def = tool_def
        self.circuit_breaker = CircuitBreaker()
        self.logger = structlog.get_logger()
    
    async def invoke(
        self,
        method_name: str,
        **kwargs
    ) -> ToolResult:
        """
        Invoke tool method with:
        - Retry logic (exponential backoff)
        - Circuit breaker (prevent cascading failures)
        - Structured logging (trace_id correlation)
        - Timeout enforcement
        """
        
        if self.circuit_breaker.is_open():
            return ToolResult(
                success=False,
                error=CircuitBreakerOpenError(),
            )
        
        retry_policy = self.tool_def.retry_policy
        attempt = 0
        
        while attempt < retry_policy.max_attempts:
            try:
                self.logger.info(
                    "tool.invoke.start",
                    tool_id=self.tool_def.id,
                    method=method_name,
                    attempt=attempt + 1,
                )
                
                # Invoke with timeout
                method = getattr(self.tool, method_name)
                start = time.time()
                value = await asyncio.wait_for(
                    method(**kwargs),
                    timeout=self.tool_def.timeout_seconds,
                )
                duration = int((time.time() - start) * 1000)
                
                self.logger.info(
                    "tool.invoke.success",
                    tool_id=self.tool_def.id,
                    duration_ms=duration,
                    attempt=attempt + 1,
                )
                
                self.circuit_breaker.record_success()
                
                return ToolResult(
                    success=True,
                    value=value,
                    duration_ms=duration,
                    attempt_number=attempt + 1,
                    retry_count=attempt,
                )
                
            except asyncio.TimeoutError as e:
                self.logger.warning(
                    "tool.invoke.timeout",
                    tool_id=self.tool_def.id,
                    attempt=attempt + 1,
                )
                attempt += 1
                if attempt >= retry_policy.max_attempts:
                    self.circuit_breaker.record_failure()
                    return ToolResult(
                        success=False,
                        error=ToolTimeoutError(self.tool_def.id),
                        attempt_number=attempt,
                        retry_count=attempt - 1,
                    )
                
                delay = self._calculate_backoff(
                    attempt, retry_policy
                )
                await asyncio.sleep(delay / 1000)
            
            except Exception as e:
                self.logger.error(
                    "tool.invoke.error",
                    tool_id=self.tool_def.id,
                    error=str(e),
                    attempt=attempt + 1,
                )
                attempt += 1
                if attempt >= retry_policy.max_attempts:
                    self.circuit_breaker.record_failure()
                    return ToolResult(
                        success=False,
                        error=ToolExecutionError(self.tool_def.id, str(e)),
                        attempt_number=attempt,
                        retry_count=attempt - 1,
                    )
                
                delay = self._calculate_backoff(
                    attempt, retry_policy
                )
                await asyncio.sleep(delay / 1000)
        
        return ToolResult(success=False, error=ToolMaxRetriesExceeded())
    
    def _calculate_backoff(self, attempt: int, policy: RetryPolicy) -> float:
        """Calculate exponential backoff with jitter."""
        delay = policy.initial_delay_ms * (policy.backoff_multiplier ** attempt)
        delay = min(delay, policy.max_delay_ms)
        if policy.jitter:
            delay *= random.uniform(0.8, 1.2)
        return delay
```

#### Adapter B: MCPToolAdapter

```python
class MCPToolAdapter:
    """Bridges MCP server tools into tool registry."""
    
    def __init__(self, mcp_server_url: str, tool_def: ToolDefinition):
        self.mcp_server_url = mcp_server_url
        self.tool_def = tool_def
        self.circuit_breaker = CircuitBreaker()
        self.logger = structlog.get_logger()
        self._session: MCPSession | None = None
    
    async def invoke(self, tool_name: str, **kwargs) -> ToolResult:
        """
        Invoke MCP tool with:
        - Connection management
        - Message protocol handling
        - Retry logic (with backoff)
        - Circuit breaker
        - Logging
        """
        
        if self.circuit_breaker.is_open():
            return ToolResult(
                success=False,
                error=CircuitBreakerOpenError(),
            )
        
        retry_policy = self.tool_def.retry_policy
        attempt = 0
        
        while attempt < retry_policy.max_attempts:
            try:
                self.logger.info(
                    "mcp_tool.invoke.start",
                    tool_id=self.tool_def.id,
                    mcp_server=self.mcp_server_url,
                    attempt=attempt + 1,
                )
                
                # Ensure connected
                session = await self._get_session()
                
                start = time.time()
                result = await asyncio.wait_for(
                    session.call_tool(tool_name, **kwargs),
                    timeout=self.tool_def.timeout_seconds,
                )
                duration = int((time.time() - start) * 1000)
                
                self.logger.info(
                    "mcp_tool.invoke.success",
                    tool_id=self.tool_def.id,
                    duration_ms=duration,
                )
                
                self.circuit_breaker.record_success()
                
                return ToolResult(
                    success=True,
                    value=result.content,
                    duration_ms=duration,
                    attempt_number=attempt + 1,
                    retry_count=attempt,
                )
                
            except (asyncio.TimeoutError, MCPConnectionError) as e:
                self.logger.warning(
                    "mcp_tool.invoke.error",
                    tool_id=self.tool_def.id,
                    error=str(e),
                    attempt=attempt + 1,
                )
                await self._close_session()  # Reset connection
                attempt += 1
                
                if attempt >= retry_policy.max_attempts:
                    self.circuit_breaker.record_failure()
                    return ToolResult(
                        success=False,
                        error=MCPToolError(self.tool_def.id, str(e)),
                        attempt_number=attempt,
                        retry_count=attempt - 1,
                    )
                
                delay = self._calculate_backoff(attempt, retry_policy)
                await asyncio.sleep(delay / 1000)
    
    async def _get_session(self) -> MCPSession:
        """Get or create MCP session."""
        if self._session is None or not self._session.is_connected():
            self._session = await MCPSession.connect(self.mcp_server_url)
        return self._session
    
    async def _close_session(self) -> None:
        """Close MCP session."""
        if self._session is not None:
            await self._session.close()
            self._session = None
```

---

### 2.5 Resilience Strategy

#### Strategy 1: Exponential Backoff with Jitter

```
Attempt 1: Fail immediately
Attempt 2: Wait 100ms ± 20% (80-120ms)
Attempt 3: Wait 200ms ± 20% (160-240ms)
Attempt 4: Wait 400ms ± 20% (capped at 30s)

Formula: delay = min(initial * multiplier^attempt, max) * jitter_factor
```

#### Strategy 2: Circuit Breaker Pattern

```
CLOSED (normal operation)
  ↓ (5 failures → OPEN)
OPEN (reject all requests, fail fast)
  ↓ (60s timeout → HALF_OPEN)
HALF_OPEN (test recovery)
  ↓ (2 successes → CLOSED)
CLOSED (resume normal)
```

#### Strategy 3: Fallback Cascades

```python
class RepositoryScannerTool:
    """Scan repository with fallbacks."""
    
    async def scan_with_fallback(self, repo_path: str) -> RepositoryKnowledge:
        """
        Try multiple scan strategies in order:
        1. Full AST + git analysis
        2. Simplified file listing + git
        3. File listing only
        4. Empty knowledge (fail gracefully)
        """
        
        strategies = [
            ("ast_scan", self._scan_with_ast),
            ("simple_scan", self._scan_simple),
            ("files_only", self._scan_files),
            ("empty", self._scan_empty),
        ]
        
        for strategy_name, strategy_fn in strategies:
            try:
                self.logger.info(f"Trying {strategy_name}")
                result = await asyncio.wait_for(
                    strategy_fn(repo_path),
                    timeout=5,
                )
                return result
            except Exception as e:
                self.logger.warning(
                    f"Strategy {strategy_name} failed: {e}, trying next"
                )
                continue
        
        raise AllStrategiesFailed(repo_path)
```

#### Strategy 4: Failure Classifications

```python
class ToolError(Exception):
    """Base for all tool errors."""
    RECOVERABLE = False  # Retry?
    
class ToolTimeoutError(ToolError):
    RECOVERABLE = True   # Try again, maybe next time faster
    
class ToolConnectionError(ToolError):
    RECOVERABLE = True   # Network issue, retry with backoff
    
class ToolPermissionError(ToolError):
    RECOVERABLE = False  # Won't work, skip retries
    
class CircuitBreakerOpenError(ToolError):
    RECOVERABLE = False  # Tool is down, fail fast
    
class ToolValidationError(ToolError):
    RECOVERABLE = False  # Bad input, don't retry
```

---

## Part 3: Integration with MCP

### MCP Tool Mapping (Future)

Common MCP tools we'll likely expose:

| MCP Tool | Local Equivalent | Adapter |
|----------|------------------|---------|
| `git::git` | GitExecutor | MCPToolAdapter |
| `filesystem::read` | RepositoryScanner | MCPToolAdapter |
| `bash::run` | (shell execution, controlled) | MCPToolAdapter (restricted) |
| `web::fetch` | (future integration) | MCPToolAdapter |

### Non-Goals for Phase 4
- Do not expose reasoning agents as MCP tools (they're stateless, not services)
- Do not expose LLM provider as tool (it's infrastructure)
- MCP integration is Phase 5+ capability

---

## Part 4: Implementation Roadmap

### Phase 4a: Tool Registry Foundation (Week 1-2)

**Deliverables:**
- [ ] `ToolRegistry` class with registration/access control
- [ ] `ToolDefinition` schema
- [ ] `AgentToolPolicy` with whitelisting
- [ ] Agent identity/authentication stub
- [ ] Unit tests for registry

**Code Changes:**
- Create `src/mentor/application/tools/registry.py`
- Create `src/mentor/application/tools/definitions.py`
- Create `src/mentor/application/tools/errors.py`

---

### Phase 4b: Resilience Layer (Week 2-3)

**Deliverables:**
- [ ] `RetryPolicy` with exponential backoff
- [ ] `CircuitBreaker` implementation
- [ ] `ToolResult[T]` wrapper type
- [ ] Structured logging integration
- [ ] Unit tests

**Code Changes:**
- Create `src/mentor/application/tools/resilience.py`
- Add structured logging to all tool invocations

---

### Phase 4c: Local Tool Adapter (Week 3)

**Deliverables:**
- [ ] `LocalToolAdapter` wrapping current tools
- [ ] Convert current tools to async where needed
- [ ] Migrate RepositoryScanner, GitExecutor, etc.
- [ ] Integration tests

**Code Changes:**
- Create `src/mentor/application/tools/adapters/local_adapter.py`
- Refactor execution layer tools to support async
- Wire registry into workflows

---

### Phase 4d: Workflow Integration (Week 4)

**Deliverables:**
- [ ] Update ReviewWorkflow to use registry
- [ ] Update RefactorWorkflow to use registry
- [ ] CLI apply/undo using registry
- [ ] End-to-end tests
- [ ] Documentation

**Code Changes:**
- Modify `src/mentor/application/workflows/review_workflow.py`
- Modify `src/mentor/application/workflows/refactor_workflow.py`
- Update CLI `apply/undo` commands
- Update orchestrator to pass registry to workflows

---

### Phase 5: MCP Adapter (Future)

**Deliverables:**
- [ ] `MCPToolAdapter` implementation
- [ ] MCP session management
- [ ] Tool discovery from MCP server
- [ ] Integration tests with mock MCP server

**Code Changes:**
- Create `src/mentor/application/tools/adapters/mcp_adapter.py`
- Create MCP session layer

---

### Phase 6: Advanced Tool Features (Future)

**Deliverables:**
- [ ] Conditional tool access (role-based)
- [ ] Tool audit logging
- [ ] Tool usage metrics
- [ ] Tool versioning/compatibility
- [ ] Tool marketplace/discovery

---

## Part 5: Data Model Examples

### Tool Definition Registry Entry

```python
# src/mentor/application/tools/definitions.py

TOOL_REGISTRY_SEED = {
    "repo_scanner": ToolDefinition(
        id="repo_scanner",
        name="Repository Scanner",
        description="Scan repository structure, list files, extract symbols",
        category=ToolCategory.READ,
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "follow_symlinks": {"type": "boolean", "default": False},
            },
            "required": ["repo_path"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "file_list": {"type": "array", "items": {"type": "string"}},
                "symbols": {"type": "object"},
                "git_metadata": {"type": "object"},
            },
        },
        adapter_type="local",
        retry_policy=RetryPolicy(
            max_attempts=3,
            initial_delay_ms=100,
            backoff_multiplier=2.0,
        ),
        timeout_seconds=30,
        requires_approval=False,
    ),
    
    "git_executor": ToolDefinition(
        id="git_executor",
        name="Git Executor",
        description="Execute git commands (commit, branch, checkout, etc)",
        category=ToolCategory.VCS,
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "command": {
                    "type": "string",
                    "enum": ["commit", "branch", "checkout", "revert", "status"],
                },
                "args": {"type": "object"},
            },
            "required": ["repo_path", "command"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "returncode": {"type": "integer"},
                "stdout": {"type": "string"},
                "stderr": {"type": "string"},
            },
        },
        adapter_type="local",
        retry_policy=RetryPolicy(max_attempts=2),
        timeout_seconds=60,
        requires_approval=True,  # Git modifies state
    ),
    
    "diff_applier": ToolDefinition(
        id="diff_applier",
        name="Diff Applier",
        description="Apply unified diff to repository",
        category=ToolCategory.WRITE,
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "diff_text": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
            "required": ["repo_path", "diff_text"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "applied_files": {"type": "array", "items": {"type": "string"}},
                "errors": {"type": "array", "items": {"type": "string"}},
            },
        },
        adapter_type="local",
        retry_policy=RetryPolicy(max_attempts=1),  # No retries for write ops
        timeout_seconds=30,
        requires_approval=True,
    ),
}

# Agent access policies
AGENT_POLICIES = {
    "review_workflow": AgentToolPolicy(
        agent_id="review_workflow",
        allowed_tools=["repo_scanner"],  # Read-only
    ),
    
    "refactor_workflow": AgentToolPolicy(
        agent_id="refactor_workflow",
        allowed_tools=["repo_scanner"],  # Read-only
    ),
    
    "apply_agent": AgentToolPolicy(
        agent_id="apply_agent",
        allowed_tools=[
            "diff_applier",
            "git_executor",
            "verifier",
        ],  # Write operations
    ),
    
    "undo_agent": AgentToolPolicy(
        agent_id="undo_agent",
        allowed_tools=[
            "git_executor",  # Only revert/checkout commands allowed
        ],
    ),
}
```

---

## Part 6: Error Handling Specification

### Error Chain Example

```python
# Tool invocation with comprehensive error handling

try:
    result = await registry.invoke_tool(
        tool_id="diff_applier",
        method="apply",
        agent_id="apply_agent",
        repo_path="/path/to/repo",
        diff_text="...",
        dry_run=True,
    )
    
    if not result.success:
        match result.error:
            case ToolAccessDenied():
                logger.error("Agent not authorized for tool")
                # Block silently, return error to user
                
            case CircuitBreakerOpenError():
                logger.error("Tool is down, try again later")
                # Service degradation mode
                
            case ToolTimeoutError():
                logger.warning(f"Tool slow after {result.retry_count} retries")
                # May still be usable, user can retry
                
            case ToolExecutionError(error_msg):
                logger.error(f"Tool failed: {error_msg}")
                # Request user to fix inputs or try again
                
            case _:
                logger.error(f"Unknown tool error: {result.error}")
        
        raise ToolInvocationFailed(result.error)
    
    # Success path
    verification = result.value
    logger.info(f"Tool succeeded: {verification}")

except ToolInvocationFailed as e:
    # User-facing error
    print(f"Could not apply patch: {e.error}")
    print(f"Attempts: {e.result.attempt_number}")
    print(f"Last error: {e.result.error}")
```

---

## Part 7: Migration Path from Current State

### Current (Phase 2-3)

```python
# Before: Direct tool instantiation

class ReviewWorkflow:
    def execute(self, context):
        scanner = RepositoryScanner(repo_path)
        repo = scanner.scan()  # Direct call, no resilience
```

### Transition (Phase 4a)

```python
# Parallel: Registry exists, workflows gradually migrate

class ReviewWorkflow:
    def __init__(self, provider, registry: ToolRegistry):
        self.provider = provider
        self.registry = registry
    
    def execute(self, context):
        scanner = self.registry.get_tool("repo_scanner", agent_id="review_workflow")
        repo = await scanner.invoke("scan", repo_path=context.workspace_snapshot["path"])
```

### Target (Phase 4+)

```python
# After: All tools via registry, full resilience

class ReviewWorkflow:
    def __init__(self, provider, registry: ToolRegistry):
        self.provider = provider
        self.registry = registry
    
    async def execute(self, context):
        result = await self.registry.invoke_tool(
            tool_id="repo_scanner",
            method="scan",
            agent_id="review_workflow",
            repo_path=context.workspace_snapshot["path"],
        )
        
        if not result.success:
            logger.error(f"Repository scan failed: {result.error}")
            raise WorkflowExecutionError("Cannot proceed without repo analysis")
        
        repo = result.value
        # ... rest of workflow
```

---

## Part 8: Security & Governance

### Access Control Matrix

```
┌─────────────────┬───────┬───────┬────────┬──────┐
│ Agent           │ Read  │ Write │ Modify │ Undo │
├─────────────────┼───────┼───────┼────────┼──────┤
│ ReviewWorkflow  │ ✅    │ ❌    │ ❌     │ ❌   │
│ RefactorWf      │ ✅    │ ❌    │ ❌     │ ❌   │
│ ApplyAgent      │ ✅    │ ✅    │ ✅ *   │ ❌   │
│ UndoAgent       │ ✅    │ ❌    │ ❌     │ ✅ * │
│ VerifyAgent     │ ✅    │ ❌    │ ❌     │ ❌   │
└─────────────────┴───────┴───────┴────────┴──────┘

* Requires human approval before execution
```

### Audit Logging

Every tool invocation logs:
- Who called it (agent_id)
- What tool (tool_id)
- When (timestamp)
- Arguments (sanitized)
- Result (success/failure)
- Duration and attempt count
- Trace ID for correlation

---

## Part 9: Testing Strategy

### Unit Tests (Per Component)

```python
def test_tool_registry_enforces_access_control():
    """Agent cannot access tools not in whitelist."""
    registry = ToolRegistry()
    registry.register_tool(TOOL_REGISTRY_SEED["diff_applier"])
    registry.set_agent_policy(AgentToolPolicy(
        agent_id="review_workflow",
        allowed_tools=["repo_scanner"],  # No diff_applier
    ))
    
    with pytest.raises(ToolAccessDenied):
        registry.get_tool("diff_applier", "review_workflow")

def test_local_adapter_retries_on_timeout():
    """Adapter retries with exponential backoff."""
    tool = MockTool(failures=2)  # Fail twice
    adapter = LocalToolAdapter(tool, TOOL_DEFS["repo_scanner"])
    
    result = asyncio.run(adapter.invoke("scan", repo_path="."))
    assert result.success
    assert result.retry_count == 2  # Succeeded on 3rd attempt

def test_circuit_breaker_opens_after_threshold():
    """Circuit breaker prevents cascading failures."""
    tool = MockTool(always_fails=True)
    adapter = LocalToolAdapter(tool, TOOL_DEFS["repo_scanner"])
    
    for _ in range(5):  # Threshold
        asyncio.run(adapter.invoke("scan", repo_path="."))
    
    # Next call should fail-fast without trying
    result = asyncio.run(adapter.invoke("scan", repo_path="."))
    assert isinstance(result.error, CircuitBreakerOpenError)
```

### Integration Tests (Workflows + Registry)

```python
@pytest.mark.asyncio
async def test_review_workflow_with_registry():
    """Full workflow using tool registry."""
    registry = setup_test_registry()
    workflow = ReviewWorkflow(provider=MockProvider(), registry=registry)
    
    result = await workflow.execute(TaskContext(...))
    
    assert result.findings  # Had access to repo_scanner
    assert result.recommendations
```

---

## Part 10: Monitoring & Observability

### Metrics to Collect

```python
class ToolMetrics:
    # Per tool
    invocation_count: Counter
    success_rate: Gauge           # % successful
    avg_duration_ms: Histogram
    retry_count: Histogram
    circuit_breaker_trips: Counter
    
    # Per agent
    tool_access_denied_count: Counter
    most_used_tools: dict[str, int]
    
    # Per error type
    error_counts: dict[str, int]
```

### Logging Events

```
tool.registry.access_denied
  - agent: "review_workflow"
  - tool: "diff_applier"
  - reason: "not in whitelist"

tool.invoke.start
  - tool_id: "repo_scanner"
  - agent_id: "review_workflow"
  - attempt: 1

tool.invoke.success
  - tool_id: "repo_scanner"
  - duration_ms: 245
  - attempt: 1

tool.invoke.retry
  - tool_id: "repo_scanner"
  - error: "timeout"
  - next_delay_ms: 100
  - attempt: 1

tool.circuit_breaker.open
  - tool_id: "repo_scanner"
  - failure_count: 5

tool.circuit_breaker.half_open
  - tool_id: "repo_scanner"
```

---

## Summary & Next Steps

### What We've Designed

✅ **Tool Registry** — Central control point for tool discovery, registration, access
✅ **Agent Scoping** — Each agent has whitelist of available tools
✅ **Dual Adapters** — Local + MCP tool support with unified interface
✅ **Resilience** — Exponential backoff, circuit breakers, failure cascades
✅ **Observability** — Structured logging, metrics, audit trail
✅ **Security** — Access control, approval gates, audit logging
✅ **Extensibility** — MCP-ready, pluggable adapters, tool discovery

### What's Left for Implementation

1. **Phase 4a** — Build tool registry + definitions
2. **Phase 4b** — Implement resilience layer (retry, circuit breaker)
3. **Phase 4c** — Create LocalToolAdapter, migrate current tools
4. **Phase 4d** — Integrate registry into workflows and CLI
5. **Phase 5** — MCP adapter for external tools

### Design Principles Preserved

- ✅ LLMs still never mutate state (tools do that)
- ✅ Reasoning agents remain stateless
- ✅ Human approval required for destructive operations
- ✅ Structured logging and tracing throughout
- ✅ Clean architecture dependencies maintained

---

**Document Version:** 1.0  
**Last Updated:** 2026-07-28  
**Next Review:** After Phase 4a completion
