"""Regression tests for ApplyWorkflow: promotion of apply mechanics (preflight
checks, patch application, verification, rollback-on-failure) out of the CLI
and into a first-class application workflow, at parity with Review/Explain/
Refactor.
"""

from pathlib import Path

import pytest
from git import Repo

from mentor.application.workflows.apply_workflow import ApplyPreflightError, ApplyWorkflow
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.recommendation.models import PatchProposal


def _make_repo(path: Path) -> Repo:
    repo = Repo.init(path)
    (path / "hello.txt").write_text("hello\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("initial")
    return repo


def _make_patch(changes: str | None = None) -> PatchProposal:
    return PatchProposal(
        changes=changes
        or """*** Begin Patch
*** Update File: hello.txt
@@
-hello
+changed
""",
        description="Change greeting",
    )


@pytest.mark.asyncio
async def test_apply_workflow_applies_patch_and_returns_verification_result(
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    patch = _make_patch()
    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})

    workflow = ApplyWorkflow()
    result = await workflow.execute(tc, patch=patch, repo_path=str(repo_path))

    assert result.verification_result is not None
    assert result.verification_result.passed is True
    assert "Patch applied successfully" in result.report
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "changed\n"


@pytest.mark.asyncio
async def test_apply_workflow_dry_run_does_not_mutate_repository(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo = _make_repo(repo_path)
    initial_commit = repo.head.commit.hexsha
    patch = _make_patch()
    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})

    workflow = ApplyWorkflow()
    result = await workflow.execute(tc, patch=patch, repo_path=str(repo_path), dry_run=True)

    assert "Dry-run verification" in result.report
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"
    assert Repo(repo_path).head.commit.hexsha == initial_commit


@pytest.mark.asyncio
async def test_apply_workflow_blocks_on_dirty_working_tree(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    (repo_path / "untracked.txt").write_text("oops\n", encoding="utf-8")
    patch = _make_patch()
    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})

    workflow = ApplyWorkflow()
    with pytest.raises(ApplyPreflightError):
        await workflow.execute(tc, patch=patch, repo_path=str(repo_path))

    # No mutation should have happened - the preflight check ran before
    # any applier was invoked.
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"


@pytest.mark.asyncio
async def test_apply_workflow_force_bypasses_dirty_tree_check(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    (repo_path / "untracked.txt").write_text("oops\n", encoding="utf-8")
    patch = _make_patch()
    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})

    workflow = ApplyWorkflow()
    result = await workflow.execute(tc, patch=patch, repo_path=str(repo_path), force=True)

    assert result.verification_result is not None
    assert result.verification_result.passed is True


@pytest.mark.asyncio
async def test_apply_workflow_rolls_back_failed_apply(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo = _make_repo(repo_path)
    initial_commit = repo.head.commit.hexsha
    patch = _make_patch(
        """*** Begin Patch
*** Update File: hello.txt
@@
-missing
+changed
"""
    )
    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})

    workflow = ApplyWorkflow()
    result = await workflow.execute(tc, patch=patch, repo_path=str(repo_path))

    assert result.verification_result is not None
    assert result.verification_result.passed is False
    assert "Apply failed" in result.report
    assert Repo(repo_path).head.commit.hexsha == initial_commit
