"""Regression tests for Orchestrator.run_apply / run_undo: verifies the
Orchestrator entrypoints added when apply/undo were promoted into first-class
ApplyWorkflow/UndoWorkflow classes persist artifacts correctly and - since
apply/undo do no LLM reasoning - never force construction of a model provider.
"""

from pathlib import Path
from uuid import uuid4

import pytest
from git import Repo

from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.domain.recommendation.models import PatchProposal, VerificationResult
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


def _make_repo(path: Path) -> Repo:
    repo = Repo.init(path)
    (path / "hello.txt").write_text("hello\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("initial")
    return repo


def _make_patch() -> PatchProposal:
    return PatchProposal(
        changes="""*** Begin Patch
*** Update File: hello.txt
@@
-hello
+changed
""",
        description="Change greeting",
    )


@pytest.mark.asyncio
async def test_run_apply_persists_and_links_verification_result(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    patch = _make_patch()

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    repository.save_artifact(patch)
    session_id = str(uuid4())

    orch = Orchestrator(session_repo=repository)
    result = await orch.run_apply(patch, str(repo_path), session_id=session_id)

    assert result.verification_result is not None
    assert result.verification_result.passed is True

    stored = repository.get_artifact(str(result.verification_result.id))
    assert isinstance(stored, VerificationResult)
    assert len(repository.list_artifacts("VerificationResult", limit=10)) == 1


@pytest.mark.asyncio
async def test_run_apply_dry_run_does_not_persist_verification_result(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    patch = _make_patch()

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    repository.save_artifact(patch)
    session_id = str(uuid4())

    orch = Orchestrator(session_repo=repository)
    result = await orch.run_apply(patch, str(repo_path), session_id=session_id, dry_run=True)

    assert result.verification_result is not None
    assert len(repository.list_artifacts("VerificationResult", limit=10)) == 0


@pytest.mark.asyncio
async def test_run_apply_never_constructs_llm_provider(tmp_path: Path, monkeypatch) -> None:
    """Regression test: apply/undo have nothing to do with LLM reasoning, so
    constructing an Orchestrator for them must not eagerly build a provider -
    this decouples apply/undo from an unrelated or misconfigured
    MODEL_PROVIDER setting.
    """
    import mentor.application.orchestrator.orchestrator as orch_mod

    def _boom(*args, **kwargs):
        raise AssertionError("create_provider must not be called for run_apply")

    monkeypatch.setattr(orch_mod, "create_provider", _boom)

    repo_path = tmp_path / "repo"
    _make_repo(repo_path)
    patch = _make_patch()

    orch = Orchestrator()
    result = await orch.run_apply(patch, str(repo_path))

    assert result.verification_result is not None
    assert result.verification_result.passed is True


@pytest.mark.asyncio
async def test_run_undo_reverts_last_commit(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo = _make_repo(repo_path)
    initial_commit = repo.head.commit.hexsha
    (repo_path / "hello.txt").write_text("changed\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("second")

    orch = Orchestrator()
    result = await orch.run_undo(str(repo_path))

    assert result.report == "Reverted last commit"
    assert Repo(repo_path).head.commit.hexsha == initial_commit
