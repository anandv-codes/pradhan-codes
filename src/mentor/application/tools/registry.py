"""Central tool registry with access control."""

from __future__ import annotations

import structlog
from typing import Any, Optional
from uuid import UUID

from mentor.application.tools.errors import (
    AgentPolicyNotFound,
    ToolAccessDenied,
    ToolNotFound,
)
from mentor.application.tools.models import (
    AgentToolPolicy,
    ToolCategory,
    ToolDefinition,
    ToolRegistryStats,
)


class ToolRegistry:
    """Central registry for tools with access control and policies."""

    def __init__(self) -> None:
        """Initialize tool registry."""
        self._tools: dict[str, ToolDefinition] = {}
        self._agent_policies: dict[str, AgentToolPolicy] = {}
        self._logger = structlog.get_logger()

    def register_tool(self, tool_def: ToolDefinition) -> None:
        """Register a tool with metadata and capabilities.

        Args:
            tool_def: Tool definition with metadata

        Raises:
            ValueError: If tool already registered with different definition
        """
        if tool_def.id in self._tools:
            existing = self._tools[tool_def.id]
            if existing != tool_def:
                self._logger.warning(
                    "tool.registry.duplicate_registration",
                    tool_id=tool_def.id,
                    action="ignoring new definition",
                )
                return

        self._tools[tool_def.id] = tool_def
        self._logger.info(
            "tool.registry.tool_registered",
            tool_id=tool_def.id,
            tool_name=tool_def.name,
            category=tool_def.category,
            adapter_type=tool_def.adapter_type,
        )

    def register_tools(self, tool_defs: dict[str, ToolDefinition]) -> None:
        """Register multiple tools at once.

        Args:
            tool_defs: Dictionary mapping tool_id to ToolDefinition
        """
        for tool_def in tool_defs.values():
            self.register_tool(tool_def)

    def set_agent_policy(self, policy: AgentToolPolicy) -> None:
        """Set access policy for an agent.

        Args:
            policy: Agent tool policy with whitelist of allowed tools

        Raises:
            ValueError: If policy references non-existent tools
        """
        # Validate that all allowed tools are registered
        for tool_id in policy.allowed_tools:
            if tool_id not in self._tools:
                self._logger.warning(
                    "tool.registry.policy_invalid_tool",
                    agent_id=policy.agent_id,
                    tool_id=tool_id,
                    action="not registered",
                )

        self._agent_policies[policy.agent_id] = policy
        self._logger.info(
            "tool.registry.policy_set",
            agent_id=policy.agent_id,
            allowed_tools_count=len(policy.allowed_tools),
            allowed_tools=",".join(policy.allowed_tools),
        )

    def get_tool(self, tool_id: str, agent_id: str) -> ToolDefinition:
        """Get tool definition if agent has permission.

        Args:
            tool_id: ID of tool to retrieve
            agent_id: ID of agent requesting access

        Returns:
            ToolDefinition if access granted

        Raises:
            ToolNotFound: If tool not registered
            ToolAccessDenied: If agent lacks permission
            AgentPolicyNotFound: If agent policy not defined
        """
        # Check tool exists
        if tool_id not in self._tools:
            self._logger.warning(
                "tool.registry.tool_not_found",
                tool_id=tool_id,
                agent_id=agent_id,
            )
            raise ToolNotFound(tool_id)

        # Check agent policy exists
        if agent_id not in self._agent_policies:
            self._logger.warning(
                "tool.registry.policy_not_found",
                agent_id=agent_id,
            )
            raise AgentPolicyNotFound(agent_id)

        policy = self._agent_policies[agent_id]

        # Check access permission
        if not policy.can_access_tool(tool_id):
            self._logger.warning(
                "tool.registry.access_denied",
                agent_id=agent_id,
                tool_id=tool_id,
                allowed_tools=",".join(policy.allowed_tools),
            )
            raise ToolAccessDenied(tool_id, agent_id)

        self._logger.info(
            "tool.registry.access_granted",
            agent_id=agent_id,
            tool_id=tool_id,
        )

        return self._tools[tool_id]

    def list_available_tools(self, agent_id: str) -> list[ToolDefinition]:
        """List all tools available to an agent.

        Args:
            agent_id: ID of agent

        Returns:
            List of ToolDefinition objects agent can access

        Raises:
            AgentPolicyNotFound: If agent policy not defined
        """
        if agent_id not in self._agent_policies:
            raise AgentPolicyNotFound(agent_id)

        policy = self._agent_policies[agent_id]
        available = [
            self._tools[tool_id]
            for tool_id in policy.allowed_tools
            if tool_id in self._tools
        ]

        self._logger.info(
            "tool.registry.list_tools",
            agent_id=agent_id,
            available_count=len(available),
        )

        return available

    def get_tools_by_category(self, category: ToolCategory) -> list[ToolDefinition]:
        """Get all registered tools in a category.

        Args:
            category: Tool category

        Returns:
            List of ToolDefinition objects in category
        """
        tools = [t for t in self._tools.values() if t.category == category]
        self._logger.info(
            "tool.registry.get_by_category",
            category=category,
            count=len(tools),
        )
        return tools

    def has_tool(self, tool_id: str) -> bool:
        """Check if tool is registered.

        Args:
            tool_id: Tool ID to check

        Returns:
            True if tool registered, False otherwise
        """
        return tool_id in self._tools

    def has_policy(self, agent_id: str) -> bool:
        """Check if agent policy is defined.

        Args:
            agent_id: Agent ID to check

        Returns:
            True if policy defined, False otherwise
        """
        return agent_id in self._agent_policies

    def get_stats(self) -> ToolRegistryStats:
        """Get registry statistics.

        Returns:
            ToolRegistryStats with registry usage info
        """
        category_counts: dict[str, int] = {}
        for tool in self._tools.values():
            category_counts[tool.category.value] = (
                category_counts.get(tool.category.value, 0) + 1
            )

        return ToolRegistryStats(
            total_tools=len(self._tools),
            total_agents=len(self._agent_policies),
            tools_by_category=category_counts,
        )

    def clear(self) -> None:
        """Clear all registrations (for testing)."""
        self._tools.clear()
        self._agent_policies.clear()
        self._logger.info("tool.registry.cleared")
