from pathlib import Path

from mentor.domain.recommendation.models import Finding
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


def test_sqlite_get_artifact_concrete(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    repo = SQLiteSessionRepository(str(db))
    f = Finding(description="dbtest", file_path="b.py")
    repo.save_artifact(f)
    got = repo.get_artifact(str(f.id))
    assert got is not None
    # Should reconstruct concrete model
    assert got.__class__.__name__ == "Finding"
    assert getattr(got, "description", "") == "dbtest"
