"""Regression tests for UndoWorkflow: promotion of the undo mechanic out of
the CLI and into a first-class application workflow, at parity with
Review/Explain/Refactor/Apply.
"""

from pathlib import Path

import pytest
from git import Repo

from mentor.application.workflows.undo_workflow import UndoWorkflow
from mentor.domain.engineering_task.models import TaskContext


@pytest.mark.asyncio
async def test_undo_workflow_reverts_last_commit(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo = Repo.init(repo_path)
    (repo_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("initial")
    initial_commit = repo.head.commit.hexsha

    (repo_path / "hello.txt").write_text("changed\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("second")

    tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={})
    workflow = UndoWorkflow()
    result = await workflow.execute(tc, repo_path=str(repo_path))

    assert result.report == "Reverted last commit"
    assert Repo(repo_path).head.commit.hexsha == initial_commit
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"
