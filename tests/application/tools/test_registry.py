"""Tests for ToolRegistry."""

import pytest

from mentor.application.tools import (
    AgentPolicyNotFound,
    AgentToolPolicy,
    ToolAccessDenied,
    ToolCategory,
    ToolDefinition,
    ToolNotFound,
    ToolRegistry,
)
from mentor.application.tools.definitions import (
    AGENT_POLICIES,
    TOOL_DEFINITIONS,
)


@pytest.fixture
def registry() -> ToolRegistry:
    """Create a fresh registry for testing."""
    return ToolRegistry()


@pytest.fixture
def populated_registry() -> ToolRegistry:
    """Create registry with seed tools and policies."""
    reg = ToolRegistry()
    reg.register_tools(TOOL_DEFINITIONS)
    for policy in AGENT_POLICIES.values():
        reg.set_agent_policy(policy)
    return reg


class TestToolRegistration:
    """Test tool registration in registry."""

    def test_register_single_tool(self, registry: ToolRegistry) -> None:
        """Can register a single tool."""
        tool_def = TOOL_DEFINITIONS["repo_scanner"]
        registry.register_tool(tool_def)
        assert registry.has_tool("repo_scanner")

    def test_register_multiple_tools(self, registry: ToolRegistry) -> None:
        """Can register multiple tools at once."""
        registry.register_tools(TOOL_DEFINITIONS)
        assert registry.has_tool("repo_scanner")
        assert registry.has_tool("git_executor")
        assert registry.has_tool("diff_applier")

    def test_cannot_register_duplicate_tool(self, registry: ToolRegistry) -> None:
        """Registering same tool twice is safe (idempotent)."""
        tool_def = TOOL_DEFINITIONS["repo_scanner"]
        registry.register_tool(tool_def)
        # Register same tool again - should not raise
        registry.register_tool(tool_def)
        assert registry.has_tool("repo_scanner")

    def test_tool_not_found_returns_false(self, registry: ToolRegistry) -> None:
        """has_tool returns False for non-existent tool."""
        assert not registry.has_tool("nonexistent_tool")


class TestAgentPolicies:
    """Test agent policy management."""

    def test_set_agent_policy(self, registry: ToolRegistry) -> None:
        """Can set policy for an agent."""
        registry.register_tools(TOOL_DEFINITIONS)
        policy = AGENT_POLICIES["review_workflow"]
        registry.set_agent_policy(policy)
        assert registry.has_policy("review_workflow")

    def test_policy_with_nonexistent_tool_warning(
        self, registry: ToolRegistry, caplog
    ) -> None:
        """Setting policy with non-existent tool logs warning."""
        policy = AgentToolPolicy(
            agent_id="test_agent",
            allowed_tools=["nonexistent_tool"],
        )
        registry.set_agent_policy(policy)
        # Should not raise, but logs warning
        assert registry.has_policy("test_agent")

    def test_agent_policy_not_found_error(self, registry: ToolRegistry) -> None:
        """Getting policy for undefined agent raises error."""
        # First register a tool, then try to access with undefined agent
        registry.register_tool(TOOL_DEFINITIONS["repo_scanner"])
        with pytest.raises(AgentPolicyNotFound) as exc_info:
            registry.get_tool("repo_scanner", "undefined_agent")
        assert "undefined_agent" in str(exc_info.value)


class TestAccessControl:
    """Test access control enforcement."""

    def test_agent_can_access_allowed_tool(
        self, populated_registry: ToolRegistry
    ) -> None:
        """Agent can access tools in whitelist."""
        tool_def = populated_registry.get_tool("repo_scanner", "review_workflow")
        assert tool_def.id == "repo_scanner"

    def test_agent_cannot_access_tool_not_in_policy(
        self, populated_registry: ToolRegistry
    ) -> None:
        """Agent cannot access tools not in policy."""
        with pytest.raises(ToolAccessDenied) as exc_info:
            populated_registry.get_tool("git_executor", "review_workflow")
        assert "review_workflow" in str(exc_info.value)
        assert "git_executor" in str(exc_info.value)

    def test_agent_cannot_access_nonexistent_tool(
        self, populated_registry: ToolRegistry
    ) -> None:
        """Agent cannot access non-existent tool."""
        with pytest.raises(ToolNotFound) as exc_info:
            populated_registry.get_tool("nonexistent_tool", "review_workflow")
        assert "nonexistent_tool" in str(exc_info.value)

    def test_apply_agent_has_write_access(
        self, populated_registry: ToolRegistry
    ) -> None:
        """ApplyAgent can access modification tools."""
        # Should not raise
        diff_applier = populated_registry.get_tool("diff_applier", "apply_agent")
        assert diff_applier.requires_approval is True

    def test_undo_agent_limited_access(
        self, populated_registry: ToolRegistry
    ) -> None:
        """UndoAgent has limited access."""
        # Can access git_executor
        git = populated_registry.get_tool("git_executor", "undo_agent")
        assert git.id == "git_executor"

        # Cannot access diff_applier
        with pytest.raises(ToolAccessDenied):
            populated_registry.get_tool("diff_applier", "undo_agent")


class TestToolListing:
    """Test tool discovery and listing."""

    def test_list_available_tools_for_agent(
        self, populated_registry: ToolRegistry
    ) -> None:
        """Can list tools available to an agent."""
        tools = populated_registry.list_available_tools("review_workflow")
        tool_ids = [t.id for t in tools]
        assert "repo_scanner" in tool_ids
        assert "git_executor" not in tool_ids

    def test_list_tools_for_agent_with_no_policy(
        self, registry: ToolRegistry
    ) -> None:
        """Listing tools for undefined agent raises error."""
        with pytest.raises(AgentPolicyNotFound):
            registry.list_available_tools("undefined_agent")

    def test_get_tools_by_category(self, populated_registry: ToolRegistry) -> None:
        """Can filter tools by category."""
        read_tools = populated_registry.get_tools_by_category(ToolCategory.READ)
        assert len(read_tools) == 1
        assert read_tools[0].id == "repo_scanner"

        vcs_tools = populated_registry.get_tools_by_category(ToolCategory.VCS)
        assert len(vcs_tools) == 1
        assert vcs_tools[0].id == "git_executor"

        write_tools = populated_registry.get_tools_by_category(ToolCategory.WRITE)
        assert len(write_tools) == 2
        write_ids = {t.id for t in write_tools}
        assert "diff_applier" in write_ids
        assert "real_patch_applier" in write_ids


class TestRegistryStats:
    """Test registry statistics."""

    def test_get_stats_empty_registry(self, registry: ToolRegistry) -> None:
        """Stats on empty registry."""
        stats = registry.get_stats()
        assert stats.total_tools == 0
        assert stats.total_agents == 0

    def test_get_stats_populated_registry(
        self, populated_registry: ToolRegistry
    ) -> None:
        """Stats on populated registry."""
        stats = populated_registry.get_stats()
        assert stats.total_tools == 5
        assert stats.total_agents == 6
        assert stats.tools_by_category["read"] == 1
        assert stats.tools_by_category["vcs"] == 1
        assert stats.tools_by_category["write"] == 2
        assert stats.tools_by_category["analysis"] == 1


class TestToolDefinitions:
    """Test tool definition properties."""

    def test_tool_definition_immutable(self) -> None:
        """Tool definitions are immutable."""
        tool_def = TOOL_DEFINITIONS["repo_scanner"]
        with pytest.raises(Exception):  # TypeError for frozen dataclass
            tool_def.timeout_seconds = 60

    def test_tool_has_retry_policy(self) -> None:
        """Tools have retry policies."""
        tool = TOOL_DEFINITIONS["repo_scanner"]
        assert tool.retry_policy is not None
        assert tool.retry_policy.max_attempts > 0

    def test_tool_has_circuit_breaker_config(self) -> None:
        """Tools have circuit breaker config."""
        tool = TOOL_DEFINITIONS["repo_scanner"]
        assert tool.circuit_breaker_config is not None
        assert tool.circuit_breaker_config.failure_threshold > 0

    def test_write_tools_require_approval(self) -> None:
        """Write tools require human approval."""
        diff_applier = TOOL_DEFINITIONS["diff_applier"]
        assert diff_applier.requires_approval is True
        assert diff_applier.category == ToolCategory.WRITE


class TestAgentPolicy:
    """Test agent policy operations."""

    def test_policy_can_access_tool(self) -> None:
        """AgentToolPolicy.can_access_tool works."""
        policy = AgentToolPolicy(
            agent_id="test",
            allowed_tools=["tool1", "tool2"],
        )
        assert policy.can_access_tool("tool1")
        assert not policy.can_access_tool("tool3")

    def test_policy_overrides(self) -> None:
        """Policy can override retry and timeout settings."""
        policy = AgentToolPolicy(
            agent_id="test",
            allowed_tools=["tool1"],
            max_retries_override={"tool1": 5},
            timeout_overrides={"tool1": 60},
        )
        assert policy.max_retries_override["tool1"] == 5
        assert policy.timeout_overrides["tool1"] == 60


class TestRegistryClear:
    """Test registry clearing."""

    def test_clear_registry(self, populated_registry: ToolRegistry) -> None:
        """Can clear all registrations."""
        assert populated_registry.has_tool("repo_scanner")
        assert populated_registry.has_policy("review_workflow")

        populated_registry.clear()

        assert not populated_registry.has_tool("repo_scanner")
        assert not populated_registry.has_policy("review_workflow")
