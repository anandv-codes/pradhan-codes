from __future__ import annotations

from typing import Any

from mentor.application.reasoning.parsers import (
    parse_architecture_output,
    parse_code_review_output,
    parse_concept_teacher_output,
    parse_refactoring_output,
)
from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation
from mentor.domain.repository.models import RepositoryKnowledge


class KnowledgeSynthesizer:
    """Convert reasoner outputs into typed domain artifacts and de-duplicate simple entries.

    This is intentionally lightweight for the Phase 0 MVP: it converts JSON outputs
    from reasoners into Pydantic domain models and returns a dict of lists.
    """

    def synthesize(
        self,
        repo: RepositoryKnowledge,
        arch_out: dict[str, Any] | None,
        code_out: dict[str, Any] | None,
        teach_out: dict[str, Any] | None,
        refactor_out: dict[str, Any] | None,
    ) -> dict[str, list[Any]]:
        findings: list[Finding] = []
        recommendations: list[Recommendation] = []
        patches: list[PatchProposal] = []
        insights: list[EngineeringInsight] = []

        if arch_out:
            parsed = parse_architecture_output(arch_out)
            findings.extend(parsed.get("findings", []))
            recommendations.extend(parsed.get("recommendations", []))

        if code_out:
            parsed = parse_code_review_output(code_out)
            findings.extend(parsed.get("findings", []))
            recommendations.extend(parsed.get("recommendations", []))

        if teach_out:
            insight = parse_concept_teacher_output(teach_out)
            insights.append(insight)

        if refactor_out:
            patch = parse_refactoring_output(refactor_out)
            patches.append(patch)

        # Simple de-duplication by description/title text
        uniq_findings = []
        seen_f = set()
        for f in findings:
            key = (f.description or "").strip()
            if key and key not in seen_f:
                seen_f.add(key)
                uniq_findings.append(f)

        uniq_recs = []
        seen_r = set()
        for r in recommendations:
            key = (r.title or r.description or "").strip()
            if key and key not in seen_r:
                seen_r.add(key)
                uniq_recs.append(r)

        return {
            "findings": uniq_findings,
            "recommendations": uniq_recs,
            "patches": patches,
            "insights": insights,
        }
