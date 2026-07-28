"""Agent context policies: coarse allow-lists governing filtered context handover.

Mirrors the shape of `mentor.application.tools.models.AgentToolPolicy` — each
agent/workflow/tool gets an explicit allow-list of `ContextType`s it may
receive, rather than defaulting to "sees everything the session has ever
produced."

LIMITATION (deliberate, revisit before this governs external/MCP handoff):
this is a coarse, TYPE-level allow-list — e.g. "refactor_workflow may see
findings" — not a target-scoped filter — e.g. "refactor_workflow may see
only findings about the symbol it was asked to refactor". Type-level
filtering is enough while all context stays within this codebase's own
workflows, but before handing bundles to external MCP agents, revisit this
to add scoping by target/symbol/task so agents don't receive unrelated
findings from unrelated parts of a session.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from mentor.application.context.models import ContextBundle, ContextType


class AgentContextPolicy(BaseModel):
    """What context types an agent/workflow/tool may receive."""

    model_config = ConfigDict(frozen=False)

    agent_id: str = Field(..., min_length=1, max_length=100)
    allowed_context_types: list[ContextType] = Field(default_factory=list)

    def can_access(self, context_type: ContextType) -> bool:
        """Check if this agent may receive the given context type."""
        return context_type in self.allowed_context_types


# Coarse, initial defaults — revisit as workflows demonstrate real needs.
AGENT_CONTEXT_POLICIES: dict[str, AgentContextPolicy] = {
    "review_workflow": AgentContextPolicy(
        agent_id="review_workflow",
        allowed_context_types=[ContextType.REPOSITORY_KNOWLEDGE],
    ),
    "refactor_workflow": AgentContextPolicy(
        agent_id="refactor_workflow",
        allowed_context_types=[
            ContextType.REPOSITORY_KNOWLEDGE,
            ContextType.FINDINGS,
            ContextType.RECOMMENDATIONS,
        ],
    ),
    "explain_workflow": AgentContextPolicy(
        agent_id="explain_workflow",
        allowed_context_types=[ContextType.REPOSITORY_KNOWLEDGE],
    ),
    "apply_agent": AgentContextPolicy(
        agent_id="apply_agent",
        allowed_context_types=[
            ContextType.REPOSITORY_KNOWLEDGE,
            ContextType.PATCH_PROPOSALS,
        ],
    ),
    "undo_agent": AgentContextPolicy(
        agent_id="undo_agent",
        allowed_context_types=[],
    ),
    "verify_agent": AgentContextPolicy(
        agent_id="verify_agent",
        allowed_context_types=[
            ContextType.REPOSITORY_KNOWLEDGE,
            ContextType.PATCH_PROPOSALS,
        ],
    ),
}


def filter_context_bundle(policy: AgentContextPolicy, full: ContextBundle) -> ContextBundle:
    """Return a new `ContextBundle` containing only the fields `policy` allows.

    Fields for disallowed context types are left at their empty/None default
    rather than raising, so callers can always safely read every field of
    the returned bundle.
    """
    return ContextBundle(
        repository_knowledge=(
            full.repository_knowledge
            if policy.can_access(ContextType.REPOSITORY_KNOWLEDGE)
            else None
        ),
        findings=full.findings if policy.can_access(ContextType.FINDINGS) else [],
        recommendations=(
            full.recommendations if policy.can_access(ContextType.RECOMMENDATIONS) else []
        ),
        insights=full.insights if policy.can_access(ContextType.INSIGHTS) else [],
        patch_proposals=(
            full.patch_proposals if policy.can_access(ContextType.PATCH_PROPOSALS) else []
        ),
    )
