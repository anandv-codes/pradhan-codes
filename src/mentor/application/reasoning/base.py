from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import PatchProposal

# Reasoning modules return either a dict of typed artifact lists (e.g.
# {"findings": [...], "recommendations": [...]}) or a single typed artifact
# (EngineeringInsight, PatchProposal), depending on the reasoner.
ReasonerOutput = dict[str, list[Any]] | EngineeringInsight | PatchProposal


class Reasoner(ABC):
    """Abstract base class for reasoning modules."""

    @abstractmethod
    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        """Run the reasoner against the given context and optional kwargs.

        Returns typed domain artifacts parsed from the underlying model
        provider's structured JSON output.
        """
