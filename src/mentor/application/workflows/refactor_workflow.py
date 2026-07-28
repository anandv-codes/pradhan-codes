from __future__ import annotations

import structlog

from mentor.application.models.provider import IModelProvider
from mentor.application.reasoning.refactoring_planner import RefactoringPlanner
from mentor.application.tools.adapters.local import LocalToolAdapter
from mentor.application.tools.registry import ToolRegistry
from mentor.application.workflows.base import Workflow, WorkflowResult
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.repo_scanner import RepositoryScanner


class RefactorWorkflow(Workflow):
    """Refactor workflow: scan repository → RefactoringPlanner → patch proposal."""

    AGENT_ID = "refactor_workflow"

    def __init__(self, provider: IModelProvider, tool_registry: ToolRegistry) -> None:
        self.provider = provider
        self.tool_registry = tool_registry

    async def execute(self, context: TaskContext, target: str | None = None, **kwargs) -> WorkflowResult:
        """Execute refactor: scan → RefactoringPlanner → patch proposal → report.

        Returns a WorkflowResult containing the patch proposal and summary.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="RefactorWorkflow", target=target)

        if not target:
            raise ValueError("RefactorWorkflow.execute requires a target parameter")

        # Scan the repository via resilient adapter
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

        if repo_knowledge is not None:
            context.workspace_snapshot["repository_knowledge"] = repo_knowledge.model_dump()

        # Use the RefactoringPlanner to produce a PatchProposal
        planner = RefactoringPlanner(provider=self.provider)
        patch = planner.run(context, target=target)
        log.info("reasoner.completed", reasoner="RefactoringPlanner")

        patch_proposals = [patch] if isinstance(patch, PatchProposal) else []
        report = (
            "PatchProposal created: "
            f"id={getattr(patch, 'id', None)} "
            f"description={getattr(patch, 'description', '')[:200]}"
        )

        log.info("workflow.completed", workflow="RefactorWorkflow")

        return WorkflowResult(
            report=report,
            patch_proposals=patch_proposals,
        )

        """Execute refactor: scan → RefactoringPlanner → patch proposal → report.

        Returns a WorkflowResult containing the patch proposal and summary.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="RefactorWorkflow", target=target)

        if not target:
            raise ValueError("RefactorWorkflow.execute requires a target parameter")

        # Scan the repository so the planner can reason about real files/symbols
        repo_path = context.workspace_snapshot.get("path", ".")
        scanner = RepositoryScanner(repo_path)
        repo_knowledge = scanner.scan()
        if repo_knowledge is not None:
            context.workspace_snapshot["repository_knowledge"] = repo_knowledge.model_dump()

        # Use the RefactoringPlanner to produce a PatchProposal
        planner = RefactoringPlanner(provider=self.provider)
        patch = planner.run(context, target=target)
        log.info("reasoner.completed", reasoner="RefactoringPlanner")

        patch_proposals = [patch] if isinstance(patch, PatchProposal) else []
        report = (
            "PatchProposal created: "
            f"id={getattr(patch, 'id', None)} "
            f"description={getattr(patch, 'description', '')[:200]}"
        )

        log.info("workflow.completed", workflow="RefactorWorkflow")

        return WorkflowResult(
            report=report,
            patch_proposals=patch_proposals,
        )
