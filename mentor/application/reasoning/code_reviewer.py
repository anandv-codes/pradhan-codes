from __future__ import annotations

from typing import Any

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.base import Reasoner, ReasonerOutput
from mentor.application.reasoning.parsers import parse_code_review_output
from mentor.domain.engineering_task.models import TaskContext


class CodeReviewer(Reasoner):
    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        prompt = (
            "You are an expert code reviewer. Identify bugs, style issues, and maintainability "
            "concerns. "
            f"TaskContext: {context.model_dump()}. "
            "Respond with only JSON containing keys: summary, details, recommendations."
        )
        raw = self.provider.generate(prompt)
        try:
            import json

            parsed = json.loads(raw)
        except Exception:
            parsed = {"summary": str(raw), "details": ""}

        models = parse_code_review_output(parsed)
        return models
