from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation, VerificationResult
from mentor.domain.repository.models import RepositoryKnowledge


@dataclass
class WorkflowResult:
    """Result of a workflow execution containing typed artifacts."""

    report: str
    findings: list[Finding] = None  # type: ignore[assignment]
    recommendations: list[Recommendation] = None  # type: ignore[assignment]
    insights: list[EngineeringInsight] = None  # type: ignore[assignment]
    patch_proposals: list[PatchProposal] = None  # type: ignore[assignment]
    repository_knowledge: RepositoryKnowledge | None = None
    verification_result: VerificationResult | None = None

    def __post_init__(self) -> None:
        if self.findings is None:
            self.findings = []
        if self.recommendations is None:
            self.recommendations = []
        if self.insights is None:
            self.insights = []
        if self.patch_proposals is None:
            self.patch_proposals = []


class Workflow(ABC):
    """Abstract base class for reasoning workflows."""

    @abstractmethod
    async def execute(self, context: TaskContext, **kwargs) -> WorkflowResult:
        """Execute the workflow against the given task context.

        Returns typed artifacts and a human-readable report.
        """
        raise NotImplementedError()
