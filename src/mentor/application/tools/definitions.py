"""Tool definitions seed data and agent policies."""

from __future__ import annotations

from mentor.application.tools.models import (
    AgentToolPolicy,
    CircuitBreakerConfig,
    RetryPolicy,
    ToolCategory,
    ToolDefinition,
)

# Retry policies for different tool types
RETRY_POLICY_READ_HEAVY = RetryPolicy(
    max_attempts=3,
    initial_delay_ms=100,
    max_delay_ms=30_000,
    backoff_multiplier=2.0,
    jitter=True,
)

RETRY_POLICY_VCS = RetryPolicy(
    max_attempts=2,
    initial_delay_ms=200,
    max_delay_ms=10_000,
    backoff_multiplier=2.0,
    jitter=True,
)

RETRY_POLICY_WRITE = RetryPolicy(
    max_attempts=1,  # No retries for write operations
    initial_delay_ms=0,
    max_delay_ms=0,
    backoff_multiplier=1.0,
    jitter=False,
)

# Circuit breaker configs
CIRCUIT_BREAKER_STANDARD = CircuitBreakerConfig(
    failure_threshold=5,
    success_threshold=2,
    timeout_seconds=60,
)

CIRCUIT_BREAKER_LENIENT = CircuitBreakerConfig(
    failure_threshold=10,
    success_threshold=3,
    timeout_seconds=120,
)

# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

TOOL_REPOSITORY_SCANNER = ToolDefinition(
    id="repo_scanner",
    name="Repository Scanner",
    description="Scan repository structure, list files, extract symbols and metadata",
    category=ToolCategory.READ,
    adapter_type="local",
    retry_policy=RETRY_POLICY_READ_HEAVY,
    circuit_breaker_config=CIRCUIT_BREAKER_STANDARD,
    timeout_seconds=30,
    requires_approval=False,
    input_schema={
        "type": "object",
        "properties": {
            "repo_path": {"type": "string", "description": "Repository path"},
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
)

TOOL_GIT_EXECUTOR = ToolDefinition(
    id="git_executor",
    name="Git Executor",
    description="Execute git commands (commit, branch, checkout, revert, status)",
    category=ToolCategory.VCS,
    adapter_type="local",
    retry_policy=RETRY_POLICY_VCS,
    circuit_breaker_config=CIRCUIT_BREAKER_STANDARD,
    timeout_seconds=60,
    requires_approval=True,  # Git modifies state
    input_schema={
        "type": "object",
        "properties": {
            "repo_path": {"type": "string"},
            "command": {
                "type": "string",
                "enum": ["commit", "branch", "checkout", "revert", "status", "add"],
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
)

TOOL_DIFF_APPLIER = ToolDefinition(
    id="diff_applier",
    name="Diff Applier",
    description="Apply unified diffs to repository files",
    category=ToolCategory.WRITE,
    adapter_type="local",
    retry_policy=RETRY_POLICY_WRITE,
    circuit_breaker_config=CIRCUIT_BREAKER_STANDARD,
    timeout_seconds=30,
    requires_approval=True,  # Modifies files
    input_schema={
        "type": "object",
        "properties": {
            "repo_path": {"type": "string"},
            "diff_text": {"type": "string"},
            "dry_run": {"type": "boolean", "default": False},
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
)

TOOL_VERIFIER = ToolDefinition(
    id="verifier",
    name="Verifier",
    description="Verify that patches were applied correctly to files",
    category=ToolCategory.ANALYSIS,
    adapter_type="local",
    retry_policy=RETRY_POLICY_READ_HEAVY,
    circuit_breaker_config=CIRCUIT_BREAKER_STANDARD,
    timeout_seconds=30,
    requires_approval=False,
    input_schema={
        "type": "object",
        "properties": {
            "repo_path": {"type": "string"},
            "file_path": {"type": "string"},
            "expected_content": {"type": "string"},
        },
        "required": ["repo_path", "file_path"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "verified": {"type": "boolean"},
            "message": {"type": "string"},
        },
    },
)

TOOL_REAL_PATCH_APPLIER = ToolDefinition(
    id="real_patch_applier",
    name="Real Patch Applier",
    description="Apply git-format patches to repository",
    category=ToolCategory.WRITE,
    adapter_type="local",
    retry_policy=RETRY_POLICY_WRITE,
    circuit_breaker_config=CIRCUIT_BREAKER_STANDARD,
    timeout_seconds=30,
    requires_approval=True,  # Modifies repository
    input_schema={
        "type": "object",
        "properties": {
            "repo_path": {"type": "string"},
            "patch_text": {"type": "string"},
            "dry_run": {"type": "boolean", "default": False},
        },
        "required": ["repo_path", "patch_text"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "applied_files": {"type": "array", "items": {"type": "string"}},
            "errors": {"type": "array", "items": {"type": "string"}},
        },
    },
)

# Dictionary of all tool definitions for easy registration
TOOL_DEFINITIONS: dict[str, ToolDefinition] = {
    TOOL_REPOSITORY_SCANNER.id: TOOL_REPOSITORY_SCANNER,
    TOOL_GIT_EXECUTOR.id: TOOL_GIT_EXECUTOR,
    TOOL_DIFF_APPLIER.id: TOOL_DIFF_APPLIER,
    TOOL_VERIFIER.id: TOOL_VERIFIER,
    TOOL_REAL_PATCH_APPLIER.id: TOOL_REAL_PATCH_APPLIER,
}

# ============================================================================
# AGENT POLICIES
# ============================================================================

# Reasoning agents (read-only access to repository analysis tools)
POLICY_REVIEW_WORKFLOW = AgentToolPolicy(
    agent_id="review_workflow",
    allowed_tools=[
        "repo_scanner",  # Can scan repository
    ],
)

POLICY_REFACTOR_WORKFLOW = AgentToolPolicy(
    agent_id="refactor_workflow",
    allowed_tools=[
        "repo_scanner",  # Can scan repository
    ],
)

POLICY_EXPLAIN_WORKFLOW = AgentToolPolicy(
    agent_id="explain_workflow",
    allowed_tools=[
        "repo_scanner",  # Reference only (no calls in explain workflow currently)
    ],
)

# Execution agents (can modify code and VCS)
POLICY_APPLY_AGENT = AgentToolPolicy(
    agent_id="apply_agent",
    allowed_tools=[
        "repo_scanner",  # Can verify repository state
        "diff_applier",  # Can apply diffs
        "real_patch_applier",  # Can apply patches
        "verifier",  # Can verify patches
        "git_executor",  # Can execute git operations
    ],
)

POLICY_UNDO_AGENT = AgentToolPolicy(
    agent_id="undo_agent",
    allowed_tools=[
        "repo_scanner",  # Can check repository state
        "git_executor",  # Limited git operations (revert/checkout)
    ],
)

# Validation agents (can run analysis tools)
POLICY_VERIFY_AGENT = AgentToolPolicy(
    agent_id="verify_agent",
    allowed_tools=[
        "repo_scanner",  # Can analyze repository
        "verifier",  # Can verify changes
        "git_executor",  # Limited git (status only)
    ],
)

# Dictionary of all agent policies
AGENT_POLICIES: dict[str, AgentToolPolicy] = {
    POLICY_REVIEW_WORKFLOW.agent_id: POLICY_REVIEW_WORKFLOW,
    POLICY_REFACTOR_WORKFLOW.agent_id: POLICY_REFACTOR_WORKFLOW,
    POLICY_EXPLAIN_WORKFLOW.agent_id: POLICY_EXPLAIN_WORKFLOW,
    POLICY_APPLY_AGENT.agent_id: POLICY_APPLY_AGENT,
    POLICY_UNDO_AGENT.agent_id: POLICY_UNDO_AGENT,
    POLICY_VERIFY_AGENT.agent_id: POLICY_VERIFY_AGENT,
}
