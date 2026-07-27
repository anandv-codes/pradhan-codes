from __future__ import annotations

from typing import Any

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.base import Reasoner, ReasonerOutput
from mentor.application.reasoning.parsers import parse_architecture_output
from mentor.domain.engineering_task.models import TaskContext
from mentor.infrastructure.prompt_loader import PromptLoader


class ArchitectureReviewer(Reasoner):
    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        loader = PromptLoader()
        prompt = loader.load("architecture_reviewer", context=context.model_dump())
        raw = self.provider.generate(prompt)
        try:
            import json

            parsed = json.loads(raw)
        except Exception:
            parsed = {"summary": str(raw), "details": ""}

        models = parse_architecture_output(parsed)
        return models
