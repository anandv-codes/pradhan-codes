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
