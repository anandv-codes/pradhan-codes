from __future__ import annotations

from typing import Any

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.base import Reasoner, ReasonerOutput
from mentor.application.reasoning.parsers import parse_concept_teacher_output
from mentor.domain.engineering_task.models import TaskContext


class ConceptTeacher(Reasoner):
    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        topic = kwargs.get("topic", "a programming concept")
        prompt = (
            f"You are a senior engineer teaching {topic}. Provide a concise explanation, "
            "examples, and when to use it. "
            f"TaskContext: {context.model_dump()}. Respond with only JSON containing keys: "
            "explanation, examples, when_to_use."
        )
        raw = self.provider.generate(prompt)
        try:
            import json

            parsed = json.loads(raw)
        except Exception:
            parsed = {"topic": topic, "explanation": str(raw)}

        model = parse_concept_teacher_output(parsed)
        return model
