"""Tests for ContextBroker repository-knowledge reuse decisions."""

from pathlib import Path
from uuid import uuid4

from git import Repo

from mentor.application.context.broker import ContextBroker
from mentor.application.context.freshness import get_current_head_sha
from mentor.domain.mentor_session.models import MentorSession
from mentor.domain.repository.models import RepositoryKnowledge
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


def _make_git_repo(tmp_path: Path) -> Path:
    """Create a minimal git repository with one commit in tmp_path."""
    repo = Repo.init(tmp_path)
    repo.config_writer().set_value("user", "name", "Test").release()
    repo.config_writer().set_value("user", "email", "test@test.com").release()

    py_file = tmp_path / "hello.py"
    py_file.write_text("def hello():\n    return 'hi'\n")
    repo.index.add(["hello.py"])
    repo.index.commit("initial commit")

    return tmp_path


class TestGetCachedRepositoryKnowledge:
    """Test ContextBroker.get_cached_repository_knowledge."""

    def test_returns_none_when_no_cached_knowledge(self, tmp_path):
        repo_path = _make_git_repo(tmp_path / "repo")
        db = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
        broker = ContextBroker(session_repo=db)
        session = MentorSession()

        result = broker.get_cached_repository_knowledge(session, str(repo_path))

        assert result is None

    def test_returns_cached_knowledge_when_fresh(self, tmp_path):
        repo_path = _make_git_repo(tmp_path / "repo")
        db = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
        broker = ContextBroker(session_repo=db)

        sha = get_current_head_sha(repo_path)
        knowledge = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": sha}
        )
        db.save_artifact(knowledge)

        session = MentorSession()
        session.workspace.repository_knowledge_ids.append(knowledge.id)

        result = broker.get_cached_repository_knowledge(session, str(repo_path))

        assert result is not None
        assert result.id == knowledge.id
        assert result.file_list == ["hello.py"]

    def test_returns_none_when_stale(self, tmp_path):
        repo_path = _make_git_repo(tmp_path / "repo")
        db = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
        broker = ContextBroker(session_repo=db)

        sha = get_current_head_sha(repo_path)
        knowledge = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": sha}
        )
        db.save_artifact(knowledge)

        session = MentorSession()
        session.workspace.repository_knowledge_ids.append(knowledge.id)

        # Repo moves on to a new commit after the knowledge was cached.
        repo = Repo(repo_path)
        (repo_path / "second.py").write_text("x = 1\n")
        repo.index.add(["second.py"])
        repo.index.commit("second commit")

        result = broker.get_cached_repository_knowledge(session, str(repo_path))

        assert result is None

    def test_returns_none_when_artifact_missing(self, tmp_path):
        repo_path = _make_git_repo(tmp_path / "repo")
        db = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
        broker = ContextBroker(session_repo=db)

        session = MentorSession()
        # Points at an artifact id that was never saved (corrupted/partial state).
        session.workspace.repository_knowledge_ids.append(uuid4())

        result = broker.get_cached_repository_knowledge(session, str(repo_path))

        assert result is None

    def test_uses_latest_id_when_multiple_present(self, tmp_path):
        repo_path = _make_git_repo(tmp_path / "repo")
        db = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
        broker = ContextBroker(session_repo=db)

        sha = get_current_head_sha(repo_path)

        older = RepositoryKnowledge(
            file_list=["old.py"], symbols={}, git_metadata={"top_commit": "stale-sha"}
        )
        newer = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": sha}
        )
        db.save_artifact(older)
        db.save_artifact(newer)

        session = MentorSession()
        session.workspace.repository_knowledge_ids.append(older.id)
        session.workspace.repository_knowledge_ids.append(newer.id)

        result = broker.get_cached_repository_knowledge(session, str(repo_path))

        assert result is not None
        assert result.id == newer.id
