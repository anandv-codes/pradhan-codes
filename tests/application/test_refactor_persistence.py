from pathlib import Path
from uuid import uuid4

import pytest

from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.domain.recommendation.models import PatchProposal
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


@pytest.mark.asyncio
async def test_run_refactor_persists_patch_and_links_session(tmp_path: Path, monkeypatch) -> None:
    class Scanner:
        def __init__(self, path: str) -> None:
            self.path = path

        def scan(self):
            return None

    import mentor.application.workflows.refactor_workflow as refactor_mod

    monkeypatch.setattr(refactor_mod, "RepositoryScanner", Scanner)

    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orchestrator = Orchestrator(
        provider=MockProvider(echo_prefix="test"),
        session_repo=repository,
    )

    result = await orchestrator.run_refactor(
        {"workspace": "fixture"},
        target="ExampleService",
        session_id=session_id,
    )

    proposals = repository.list_artifacts("PatchProposal", limit=10)
    session = repository.load_session(session_id)

    assert result.startswith("PatchProposal created:")
    assert len(proposals) == 1
    assert isinstance(proposals[0], PatchProposal)
    assert session is not None
    assert proposals[0].id in session.workspace.recommendations
    assert proposals[0].id in {
        artifact.id for artifact in repository.list_artifacts_by_session(session_id)
    }
