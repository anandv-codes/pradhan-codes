from __future__ import annotations

import structlog

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.concept_teacher import ConceptTeacher
from mentor.application.workflows.base import Workflow, WorkflowResult
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.insight.models import EngineeringInsight


class ExplainWorkflow(Workflow):
    """Explain workflow: ConceptTeacher → insight → formatted explanation."""

    def __init__(self, provider: IModelProvider) -> None:
        self.provider = provider

    async def execute(self, context: TaskContext, symbol: str | None = None, **kwargs) -> WorkflowResult:
        """Execute explain: ConceptTeacher for a symbol → format → report.

        Returns a WorkflowResult containing the insight and formatted explanation.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="ExplainWorkflow", symbol=symbol)

        if not symbol:
            raise ValueError("ExplainWorkflow.execute requires a symbol parameter")

        teacher = ConceptTeacher(provider=self.provider)
        insight = teacher.run(context, topic=symbol)
        log.info("reasoner.completed", reasoner="ConceptTeacher")

        # Format the insight as human-readable text
        if not isinstance(insight, EngineeringInsight):
            report = f"No explanation available for {symbol}."
        else:
            lines = [insight.explanation.strip() or f"No explanation available for {symbol}."]

            if insight.principles:
                lines.append("")
                lines.append("Key principles:")
                lines.extend(f"- {principle}" for principle in insight.principles)

            if insight.examples:
                lines.append("")
                lines.append("Examples:")
                lines.extend(f"- {example}" for example in insight.examples)

            if insight.tradeoffs:
                lines.append("")
                lines.append(f"Trade-offs: {insight.tradeoffs}")

            report = "\n".join(lines)

        insights = [insight] if isinstance(insight, EngineeringInsight) else []

        log.info("workflow.completed", workflow="ExplainWorkflow")

        return WorkflowResult(
            report=report,
            insights=insights,
        )
