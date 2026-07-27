from __future__ import annotations

from typing import Any

from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation


def parse_architecture_output(raw: dict[str, Any]) -> dict[str, list[Any]]:
    """Convert architecture reviewer JSON into Findings and Recommendations."""
    findings: list[Finding] = []
    recommendations: list[Recommendation] = []

    summary = raw.get("summary") or "Architecture review"
    details = raw.get("details") or ""
    recs = raw.get("recommendations") or []

    # Create a primary recommendation from the summary/details
    recommendations.append(Recommendation(title=summary, description=details))

    # Create findings from any listed recommendations (if they are strings)
    for r in recs:
        if isinstance(r, str):
            findings.append(Finding(description=r))
        elif isinstance(r, dict):
            findings.append(Finding(description=r.get("description", str(r))))

    return {"findings": findings, "recommendations": recommendations}


def parse_code_review_output(raw: dict[str, Any]) -> dict[str, list[Any]]:
    findings: list[Finding] = []
    recommendations: list[Recommendation] = []

    summary = raw.get("summary") or "Code review"
    details = raw.get("details") or ""
    recs = raw.get("recommendations") or []

    recommendations.append(Recommendation(title=summary, description=details))

    for r in recs:
        if isinstance(r, str):
            findings.append(Finding(description=r))
        elif isinstance(r, dict):
            findings.append(Finding(description=r.get("description", str(r))))

    return {"findings": findings, "recommendations": recommendations}


def parse_concept_teacher_output(raw: dict[str, Any]) -> EngineeringInsight:
    topic = raw.get("topic") or "concept"
    explanation = raw.get("explanation") or raw.get("details") or ""
    examples = raw.get("examples") or []
    principles = raw.get("principles") or []
    tradeoffs = raw.get("tradeoffs")

    return EngineeringInsight(
        topic=topic,
        explanation=explanation,
        examples=examples,
        principles=principles,
        tradeoffs=tradeoffs,
    )


def parse_refactoring_output(raw: dict[str, Any]) -> PatchProposal:
    summary = raw.get("summary") or "Refactor proposal"
    plan = raw.get("plan") or []
    # join plan steps into a simple patch description for now
    changes = "\n".join(plan) if isinstance(plan, list) else str(plan)
    risks = raw.get("risks") or ""

    return PatchProposal(changes=changes or "", description=f"{summary}\nRisks: {risks}")
