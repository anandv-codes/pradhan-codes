from __future__ import annotations

from typing import Any

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.base import Reasoner, ReasonerOutput
from mentor.application.reasoning.parsers import parse_concept_teacher_output
from mentor.domain.engineering_task.models import TaskContext
from mentor.infrastructure.prompt_loader import PromptLoader


class ConceptTeacher(Reasoner):
    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        topic = kwargs.get("topic", "a programming concept")
        loader = PromptLoader()
        prompt = loader.load("concept_teacher", topic=topic, context=context.model_dump())
        raw = self.provider.generate(prompt)
        try:
            import json

            parsed = json.loads(raw)
        except Exception:
            parsed = {"topic": topic, "explanation": str(raw)}

        # The prompt only asks the provider for explanation/examples/when_to_use,
        # so a valid JSON response typically has no "topic" key. Fill it in from
        # the requested topic rather than letting parse_concept_teacher_output
        # fall back to its generic default.
        parsed.setdefault("topic", topic)

        model = parse_concept_teacher_output(parsed)
        return model
