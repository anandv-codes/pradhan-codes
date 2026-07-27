from __future__ import annotations

from typing import Any

from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation
from mentor.domain.repository.models import RepositoryKnowledge


class KnowledgeSynthesizer:
    """Aggregate already-typed reasoner outputs into de-duplicated domain artifacts.

    Reasoners (ArchitectureReviewer, CodeReviewer, ConceptTeacher, RefactoringPlanner)
    already parse the raw model provider output into typed domain models. This
    synthesizer's job is only to collect those typed artifacts across reasoners and
    remove simple duplicates, not to re-parse raw JSON.
    """

    def synthesize(
        self,
        repo: RepositoryKnowledge,
        arch_out: dict[str, list[Any]] | None,
        code_out: dict[str, list[Any]] | None,
        teach_out: EngineeringInsight | None,
        refactor_out: PatchProposal | None,
    ) -> dict[str, list[Any]]:
        findings: list[Finding] = []
        recommendations: list[Recommendation] = []
        patches: list[PatchProposal] = []
        insights: list[EngineeringInsight] = []

        if arch_out:
            findings.extend(arch_out.get("findings", []))
            recommendations.extend(arch_out.get("recommendations", []))

        if code_out:
            findings.extend(code_out.get("findings", []))
            recommendations.extend(code_out.get("recommendations", []))

        if teach_out:
            insights.append(teach_out)

        if refactor_out:
            patches.append(refactor_out)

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
