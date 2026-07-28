from __future__ import annotations

import structlog

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.architecture_reviewer import ArchitectureReviewer
from mentor.application.reasoning.code_reviewer import CodeReviewer
from mentor.application.reasoning.concept_teacher import ConceptTeacher
from mentor.application.synthesizer.synthesizer import KnowledgeSynthesizer
from mentor.application.tools.adapters.local import LocalToolAdapter
from mentor.application.tools.registry import ToolRegistry
from mentor.application.workflows.base import Workflow, WorkflowResult
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.insight.models import EngineeringInsight
from mentor.execution.repo_scanner import RepositoryScanner


class ReviewWorkflow(Workflow):
    """Review workflow: scan repository → reasoning modules → synthesize → report."""

    AGENT_ID = "review_workflow"

    def __init__(self, provider: IModelProvider, tool_registry: ToolRegistry) -> None:
        self.provider = provider
        self.tool_registry = tool_registry

    async def execute(self, context: TaskContext, **kwargs) -> WorkflowResult:
        """Execute review: repository scan -> architecture -> code -> teaching -> synth.

        Returns a WorkflowResult containing findings, recommendations, insights, and report.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="ReviewWorkflow")

        # 1) Repository scan via resilient adapter
        repo_path = context.workspace_snapshot.get("path", ".")
        tool_def = self.tool_registry.get_tool("repo_scanner", agent_id=self.AGENT_ID)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(tool_def, scanner)
        scan_result = await adapter.invoke("scan")
        repo_knowledge = scan_result.value

        log.info(
            "tool.invoked",
            tool_id="repo_scanner",
            success=scan_result.success,
            duration_ms=scan_result.duration_ms,
            attempts=scan_result.attempt_number,
        )

        # 2) Reasoning modules
        arch = ArchitectureReviewer(provider=self.provider)
        arch_out = arch.run(context)
        log.info("reasoner.completed", reasoner="ArchitectureReviewer")

        code = CodeReviewer(provider=self.provider)
        code_out = code.run(context)
        log.info("reasoner.completed", reasoner="CodeReviewer")

        teacher = ConceptTeacher(provider=self.provider)
        teach_out = teacher.run(context, topic="architecture summary")
        log.info("reasoner.completed", reasoner="ConceptTeacher")

        # 3) Synthesize typed artifacts
        synthesizer = KnowledgeSynthesizer()
        synthesized = synthesizer.synthesize(
            repo=repo_knowledge,
            arch_out=arch_out if isinstance(arch_out, dict) else None,
            code_out=code_out if isinstance(code_out, dict) else None,
            teach_out=teach_out if isinstance(teach_out, EngineeringInsight) else None,
            refactor_out=None,
        )

        findings = synthesized.get("findings", [])
        recommendations = synthesized.get("recommendations", [])
        insights = synthesized.get("insights", [])

        log.info(
            "synthesizer.completed",
            findings_count=len(findings),
            recommendations_count=len(recommendations),
            insights_count=len(insights),
        )

        # 4) Build report
        file_count = len(repo_knowledge.file_list) if repo_knowledge else 0
        symbol_count = sum(len(v) for v in repo_knowledge.symbols.values()) if repo_knowledge else 0
        report_lines = [
            f"Repository files: {file_count}",
            f"Repository symbols: {symbol_count}",
            f"Findings: {len(findings)}",
            f"Recommendations: {len(recommendations)}",
            f"Teaching topic: {getattr(teach_out, 'topic', '')}",
        ]
        report = "\n".join(report_lines)

        log.info("workflow.completed", workflow="ReviewWorkflow")

        return WorkflowResult(
            report=report,
            findings=findings,
            recommendations=recommendations,
            insights=insights,
        )

        """Execute review: repository scan -> architecture -> code -> teaching -> synth.

        Returns a WorkflowResult containing findings, recommendations, insights, and report.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="ReviewWorkflow")

        # 1) Repository scan
        repo_path = context.workspace_snapshot.get("path", ".")
        scanner = RepositoryScanner(repo_path)
        repo_knowledge = scanner.scan()

        # 2) Reasoning modules
        arch = ArchitectureReviewer(provider=self.provider)
        arch_out = arch.run(context)
        log.info("reasoner.completed", reasoner="ArchitectureReviewer")

        code = CodeReviewer(provider=self.provider)
        code_out = code.run(context)
        log.info("reasoner.completed", reasoner="CodeReviewer")

        teacher = ConceptTeacher(provider=self.provider)
        teach_out = teacher.run(context, topic="architecture summary")
        log.info("reasoner.completed", reasoner="ConceptTeacher")

        # 3) Synthesize typed artifacts
        synthesizer = KnowledgeSynthesizer()
        synthesized = synthesizer.synthesize(
            repo=repo_knowledge,
            arch_out=arch_out if isinstance(arch_out, dict) else None,
            code_out=code_out if isinstance(code_out, dict) else None,
            teach_out=teach_out if isinstance(teach_out, EngineeringInsight) else None,
            refactor_out=None,
        )

        findings = synthesized.get("findings", [])
        recommendations = synthesized.get("recommendations", [])
        insights = synthesized.get("insights", [])

        log.info(
            "synthesizer.completed",
            findings_count=len(findings),
            recommendations_count=len(recommendations),
            insights_count=len(insights),
        )

        # 4) Build report
        report_lines = [
            f"Repository files: {len(repo_knowledge.file_list)}",
            f"Repository symbols: {sum(len(v) for v in repo_knowledge.symbols.values())}",
            f"Findings: {len(findings)}",
            f"Recommendations: {len(recommendations)}",
            f"Teaching topic: {getattr(teach_out, 'topic', '')}",
        ]
        report = "\n".join(report_lines)

        log.info("workflow.completed", workflow="ReviewWorkflow")

        return WorkflowResult(
            report=report,
            findings=findings,
            recommendations=recommendations,
            insights=insights,
        )
