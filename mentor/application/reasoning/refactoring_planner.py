from __future__ import annotations

from typing import Any

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.base import Reasoner, ReasonerOutput
from mentor.application.reasoning.parsers import parse_refactoring_output
from mentor.domain.engineering_task.models import TaskContext


class RefactoringPlanner(Reasoner):
    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    def run(self, context: TaskContext, **kwargs: Any) -> ReasonerOutput:
        target = kwargs.get("target", "the codebase")
        prompt = (
            "You are an expert refactoring planner. Propose a safe, incremental refactor "
            f"plan for {target}. "
            f"TaskContext: {context.model_dump()}. Respond with only JSON containing keys: "
            "summary, plan, risks."
        )
        raw = self.provider.generate(prompt)
        try:
            import json

            parsed = json.loads(raw)
        except Exception:
            parsed = {"summary": str(raw), "plan": []}

        model = parse_refactoring_output(parsed)
        return model
