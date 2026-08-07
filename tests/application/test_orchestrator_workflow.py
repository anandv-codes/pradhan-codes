from pathlib import Path
from uuid import uuid4

import pytest

from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.domain.repository.models import RepositoryKnowledge
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


class MockScanner:
    def __init__(self, path):
        pass

    def scan(self):
        return RepositoryKnowledge(
            file_list=["src/a.py"], symbols={"src/a.py": ["Foo"]}, git_metadata={}
        )


@pytest.mark.asyncio
async def test_orchestrator_review_workflow(monkeypatch):
    # Patch the scanner used in review workflow
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", MockScanner)

    provider = MockProvider(echo_prefix="ok:")
    orch = Orchestrator(provider=provider)

    report = await orch.run_review(None)
    assert "Repository files" in report
    assert "Findings" in report
    assert "Recommendations" in report


@pytest.mark.asyncio
async def test_orchestrator_review_workflow_produces_typed_artifacts(monkeypatch):
    """Regression test: reasoner output must flow through the synthesizer as
    already-typed domain artifacts, not be re-parsed as raw JSON.

    With MockProvider's canned JSON response, each of the architecture and code
    reasoners contributes one recommendation plus two findings ("keep it
    simple", "add tests"). The two findings are duplicated across reasoners,
    so after de-duplication exactly 2 unique findings and 2 unique
    recommendations (one per reasoner, since their summaries differ) should
    remain. The teaching insight must also be included via the report.
    """
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", MockScanner)

    provider = MockProvider(echo_prefix="ok:")
    orch = Orchestrator(provider=provider)

    report = await orch.run_review(None)

    assert "Findings: 2" in report
    assert "Recommendations: 2" in report
    # ConceptTeacher now preserves the requested topic even when the provider's
    # JSON response omits a "topic" key; this also confirms teach_out reaches
    # the report instead of being silently dropped by the isinstance(dict) check.
    assert "Teaching topic: architecture summary" in report


@pytest.mark.asyncio
async def test_review_creates_persisted_task_with_artifact_ids(tmp_path: Path, monkeypatch) -> None:
    """Every run_review call with a session_id must create an EngineeringTask
    in the database whose findings/recommendations lists are non-empty,
    satisfying the domain invariant 'every CLI command creates exactly one task'.
    """
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", MockScanner)

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orch = Orchestrator(provider=MockProvider(echo_prefix="ok:"), session_repo=repository)

    await orch.run_review(None, session_id=session_id)

    session = repository.load_session(session_id)
    assert session is not None
    assert len(session.task_ids) == 1

    task = repository.load_task(str(session.task_ids[0]))
    assert task is not None
    assert len(task.findings) + len(task.recommendations) > 0


@pytest.mark.asyncio
async def test_review_persists_findings_to_dedicated_findings_collection(
    tmp_path: Path, monkeypatch
) -> None:
    """Regression test: findings must persist into session.workspace.findings,
    a dedicated collection - not session.workspace.insights, which is reserved
    for EngineeringInsight artifacts produced by ConceptTeacher. Prior to this
    fix, Finding artifacts were (semantically incorrectly) appended to the
    insights collection instead.
    """
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", MockScanner)

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orch = Orchestrator(provider=MockProvider(echo_prefix="ok:"), session_repo=repository)

    await orch.run_review(None, session_id=session_id)

    session = repository.load_session(session_id)
    assert session is not None
    assert len(session.workspace.findings) > 0

    task = repository.load_task(str(session.task_ids[0]))
    assert task is not None
    for finding_id in task.findings:
        assert finding_id in session.workspace.findings
        assert finding_id not in session.workspace.insights



@pytest.mark.asyncio
async def test_review_persists_repository_knowledge_and_links_session(
    tmp_path: Path, monkeypatch
) -> None:
    """Regression test for the gap where repo knowledge gained during one task
    (e.g. `analyze`) was discarded and unavailable to a later task (e.g.
    `refactor`) in the same session. RepositoryKnowledge must now be saved as
    an artifact and linked to both the session workspace and the task.
    """
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", MockScanner)

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orch = Orchestrator(provider=MockProvider(echo_prefix="ok:"), session_repo=repository)

    await orch.run_review(None, session_id=session_id)

    session = repository.load_session(session_id)
    assert session is not None
    assert len(session.workspace.repository_knowledge_ids) == 1

    task = repository.load_task(str(session.task_ids[0]))
    assert task is not None
    assert len(task.repository_knowledge) == 1
    assert task.repository_knowledge[0] == session.workspace.repository_knowledge_ids[0]

    stored = repository.get_artifact(str(session.workspace.repository_knowledge_ids[0]))
    assert isinstance(stored, RepositoryKnowledge)
    assert stored.file_list == ["src/a.py"]


@pytest.mark.asyncio
async def test_refactor_reuses_review_cached_repository_knowledge_without_rescanning(
    tmp_path: Path, monkeypatch
) -> None:
    """Regression test for the reported gap: repo knowledge gained during a
    `review` (analyze) task was discarded and a later `refactor` task in the
    SAME session had to rescan from disk. After ContextBroker wiring, the
    scanner is invoked exactly once across both tasks - the second task
    reuses the session's cached, still-fresh RepositoryKnowledge.
    """
    from git import Repo

    from mentor.domain.engineering_task.models import TaskContext

    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    git_repo = Repo.init(repo_path)
    git_repo.config_writer().set_value("user", "name", "Test").release()
    git_repo.config_writer().set_value("user", "email", "test@test.com").release()
    (repo_path / "hello.py").write_text("def hello():\n    return 'hi'\n")
    git_repo.index.add(["hello.py"])
    git_repo.index.commit("initial commit")

    call_count = {"scan": 0}

    class CountingScanner:
        def __init__(self, path):
            from mentor.execution.repo_scanner import RepositoryScanner

            self._real = RepositoryScanner(path)

        def scan(self):
            call_count["scan"] += 1
            return self._real.scan()

    import mentor.application.workflows.refactor_workflow as refactor_mod
    import mentor.application.workflows.review_workflow as review_mod

    monkeypatch.setattr(review_mod, "RepositoryScanner", CountingScanner)
    monkeypatch.setattr(refactor_mod, "RepositoryScanner", CountingScanner)

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orch = Orchestrator(provider=MockProvider(echo_prefix="ok:"), session_repo=repository)

    review_tc = TaskContext(
        cli_args={}, config_snapshot={}, workspace_snapshot={"path": str(repo_path)}
    )
    await orch.run_review(review_tc, session_id=session_id)

    refactor_tc = TaskContext(
        cli_args={}, config_snapshot={}, workspace_snapshot={"path": str(repo_path)}
    )
    await orch.run_refactor(refactor_tc, target="hello", session_id=session_id)

    assert call_count["scan"] == 1, "scanner should only run once; refactor must reuse the cache"

    session = repository.load_session(session_id)
    assert session is not None
    assert len(session.workspace.repository_knowledge_ids) == 1, (
        "reused knowledge must not be re-persisted as a duplicate entry"
    )

    review_task = repository.load_task(str(session.task_ids[0]))
    refactor_task = repository.load_task(str(session.task_ids[1]))
    assert review_task is not None and refactor_task is not None
    assert len(review_task.repository_knowledge) == 1
    assert len(refactor_task.repository_knowledge) == 0, (
        "refactor did not produce new repository knowledge, only reused it"
    )

