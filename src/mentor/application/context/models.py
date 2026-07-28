"""Context bundle shapes for session-aware context handover.

A `ContextBundle` is the typed payload assembled from session history and
handed to a workflow, tool, or (in future) an MCP-based agent. It groups the
artifact types the tool layer already knows about (see
`mentor.application.workflows.base.WorkflowResult`) so the same vocabulary is
used on both the "producing" and "consuming" sides of a task.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation
from mentor.domain.repository.models import RepositoryKnowledge


class ContextType(str, Enum):
    """Categories of session context that can be handed to an agent or tool.

    This is a coarse, type-level vocabulary (e.g. "can this agent see
    findings at all?"), not a target-scoped one (e.g. "can this agent see
    only findings about symbol X?"). See `AgentContextPolicy` docstring for
    the planned refinement.
    """

    REPOSITORY_KNOWLEDGE = "repository_knowledge"
    FINDINGS = "findings"
    RECOMMENDATIONS = "recommendations"
    INSIGHTS = "insights"
    PATCH_PROPOSALS = "patch_proposals"


@dataclass
class ContextBundle:
    """A filtered slice of session context, scoped to what a specific agent
    or tool is allowed to see (per `AgentContextPolicy`).

    All fields default to empty/None so a bundle can represent "nothing
    visible to this agent" without special-casing callers.
    """

    repository_knowledge: RepositoryKnowledge | None = None
    findings: list[Finding] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    insights: list[EngineeringInsight] = field(default_factory=list)
    patch_proposals: list[PatchProposal] = field(default_factory=list)
