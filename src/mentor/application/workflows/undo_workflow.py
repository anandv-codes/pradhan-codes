from __future__ import annotations

import structlog

from mentor.application.workflows.base import Workflow, WorkflowResult
from mentor.domain.engineering_task.models import TaskContext
from mentor.execution.git_executor import GitExecutor


class UndoWorkflow(Workflow):
    """Undo workflow: revert the last commit in the target repository."""

    AGENT_ID = "undo_workflow"

    def __init__(self, git_executor: GitExecutor | None = None) -> None:
        self.git_executor = git_executor or GitExecutor()

    async def execute(self, context: TaskContext, repo_path: str, **kwargs) -> WorkflowResult:
        """Revert the last commit at `repo_path` (hard reset)."""
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="UndoWorkflow")

        self.git_executor.revert_last_commit(repo_path, hard=True)

        log.info("workflow.completed", workflow="UndoWorkflow")
        return WorkflowResult(report="Reverted last commit")
