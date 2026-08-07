from __future__ import annotations

import structlog

from mentor.application.workflows.base import Workflow, WorkflowResult
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.diff_applier import DiffApplier
from mentor.execution.git_executor import GitExecutor
from mentor.execution.real_patch_applier import RealPatchApplier
from mentor.execution.verifier import Verifier

# Branches considered unsafe to apply patches to directly without --force.
PROTECTED_BRANCHES = {"main", "master"}


class ApplyPreflightError(RuntimeError):
    """Raised when a pre-apply safety check blocks the apply.

    Distinct from an unsuccessful patch application (which yields a
    VerificationResult with passed=False) - a preflight error means the
    apply never ran at all.
    """


class ApplyWorkflow(Workflow):
    """Apply workflow: preflight checks -> apply patch -> verify -> rollback on failure."""

    AGENT_ID = "apply_workflow"

    def __init__(
        self,
        git_executor: GitExecutor | None = None,
        verifier: Verifier | None = None,
    ) -> None:
        self.git_executor = git_executor or GitExecutor()
        self.verifier = verifier or Verifier()

    async def execute(
        self,
        context: TaskContext,
        patch: PatchProposal,
        repo_path: str,
        dry_run: bool = False,
        force: bool = False,
        **kwargs,
    ) -> WorkflowResult:
        """Apply `patch` to `repo_path`, verify it, and roll back on failure.

        Raises `ApplyPreflightError` if the working tree is dirty and neither
        `dry_run` nor `force` is set. A protected-branch (main/master) apply
        is allowed but surfaced as a warning in the report, since this tool
        has no dedicated branch-creation flow.
        """
        log = structlog.get_logger().bind(task_id=str(context.id), trace_id=str(context.trace_id))
        log.info("workflow.started", workflow="ApplyWorkflow", dry_run=dry_run, force=force)

        warnings: list[str] = []
        if not dry_run and not force:
            if not self.git_executor.is_working_tree_clean(repo_path):
                raise ApplyPreflightError(
                    "working tree has uncommitted or untracked changes. "
                    "Commit/stash them first, or pass --force to override."
                )
            try:
                branch = self.git_executor.current_branch(repo_path)
                if branch in PROTECTED_BRANCHES:
                    warnings.append(
                        f"applying directly on protected branch '{branch}'. "
                        "Consider using a feature branch instead."
                    )
            except Exception:
                pass

        if patch.changes.strip().startswith("*** Begin Patch"):
            applier = RealPatchApplier(diff_applier=DiffApplier(verifier=self.verifier))
        else:
            applier = DiffApplier(verifier=self.verifier)

        vr = applier.apply_patch(repo_path, patch, dry_run=dry_run)
        log.info("tool.invoked", tool_id="patch_applier", passed=vr.passed, dry_run=dry_run)

        report_lines: list[str] = [f"Warning: {w}" for w in warnings]

        if dry_run:
            status = "passed" if vr.passed else "failed"
            report_lines.append(f"Dry-run verification {status}: {vr.errors or 'no errors'}")
            log.info("workflow.completed", workflow="ApplyWorkflow", dry_run=True)
            return WorkflowResult(
                report="\n".join(report_lines),
                patch_proposals=[patch],
                verification_result=vr,
            )

        if not vr.passed:
            report_lines.append(f"Apply failed: {vr.errors}")
            if vr.commit_id:
                try:
                    self.git_executor.revert_last_commit(repo_path, hard=True)
                    report_lines.append("Rolled back last commit")
                except Exception:
                    report_lines.append("Rollback failed; manual intervention required")
            log.info("workflow.completed", workflow="ApplyWorkflow", passed=False)
            return WorkflowResult(
                report="\n".join(report_lines),
                patch_proposals=[patch],
                verification_result=vr,
            )

        report_lines.append(f"Patch applied successfully. commit={vr.commit_id}")
        log.info("workflow.completed", workflow="ApplyWorkflow", passed=True)
        return WorkflowResult(
            report="\n".join(report_lines),
            patch_proposals=[patch],
            verification_result=vr,
        )
