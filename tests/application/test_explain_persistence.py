from pathlib import Path
from uuid import uuid4

import pytest

from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.domain.insight.models import EngineeringInsight
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


@pytest.mark.asyncio
async def test_run_explain_returns_non_empty_explanation() -> None:
    orchestrator = Orchestrator(provider=MockProvider(echo_prefix="test:"))

    result = await orchestrator.run_explain({}, symbol="RepositoryScanner")

    assert result.strip() != ""
    assert "RepositoryScanner" in result


@pytest.mark.asyncio
async def test_run_explain_persists_insight_and_links_session(tmp_path: Path) -> None:
    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    session_id = str(uuid4())
    orchestrator = Orchestrator(
        provider=MockProvider(echo_prefix="test:"),
        session_repo=repository,
    )

    result = await orchestrator.run_explain(
        {"workspace": "fixture"},
        symbol="ExampleService",
        session_id=session_id,
    )

    insights = repository.list_artifacts("EngineeringInsight", limit=10)
    session = repository.load_session(session_id)

    assert result.strip() != ""
    assert len(insights) == 1
    assert isinstance(insights[0], EngineeringInsight)
    assert session is not None
    assert insights[0].id in session.workspace.insights
    assert insights[0].id in {
        artifact.id for artifact in repository.list_artifacts_by_session(session_id)
    }


@pytest.mark.asyncio
async def test_run_explain_without_session_id_does_not_persist(tmp_path: Path) -> None:
    repository = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    orchestrator = Orchestrator(
        provider=MockProvider(echo_prefix="test:"),
        session_repo=repository,
    )

    await orchestrator.run_explain({}, symbol="ExampleService")

    assert repository.list_artifacts("EngineeringInsight", limit=10) == []
