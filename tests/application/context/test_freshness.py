"""Tests for repo-state freshness checks."""

from pathlib import Path

from git import Repo

from mentor.application.context.freshness import get_current_head_sha, is_stale
from mentor.domain.repository.models import RepositoryKnowledge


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


class TestGetCurrentHeadSha:
    """Test get_current_head_sha helper."""

    def test_returns_sha_for_git_repo_with_commit(self, tmp_path):
        repo_path = _make_git_repo(tmp_path)

        sha = get_current_head_sha(repo_path)

        assert sha is not None
        assert len(sha) == 40  # full git sha length

    def test_returns_none_for_non_git_directory(self, tmp_path):
        (tmp_path / "readme.txt").write_text("hello")

        sha = get_current_head_sha(tmp_path)

        assert sha is None

    def test_returns_none_for_repo_with_no_commits(self, tmp_path):
        Repo.init(tmp_path)

        sha = get_current_head_sha(tmp_path)

        assert sha is None

    def test_sha_changes_after_new_commit(self, tmp_path):
        repo_path = _make_git_repo(tmp_path)
        first_sha = get_current_head_sha(repo_path)

        repo = Repo(repo_path)
        (repo_path / "second.py").write_text("x = 1\n")
        repo.index.add(["second.py"])
        repo.index.commit("second commit")

        second_sha = get_current_head_sha(repo_path)

        assert second_sha is not None
        assert second_sha != first_sha


class TestIsStale:
    """Test is_stale freshness decision."""

    def test_not_stale_when_commit_unchanged(self, tmp_path):
        repo_path = _make_git_repo(tmp_path)
        sha = get_current_head_sha(repo_path)
        knowledge = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": sha}
        )

        assert is_stale(knowledge, repo_path) is False

    def test_stale_after_new_commit(self, tmp_path):
        repo_path = _make_git_repo(tmp_path)
        sha = get_current_head_sha(repo_path)
        knowledge = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": sha}
        )

        repo = Repo(repo_path)
        (repo_path / "second.py").write_text("x = 1\n")
        repo.index.add(["second.py"])
        repo.index.commit("second commit")

        assert is_stale(knowledge, repo_path) is True

    def test_stale_when_stored_metadata_missing_commit(self, tmp_path):
        repo_path = _make_git_repo(tmp_path)
        knowledge = RepositoryKnowledge(file_list=["hello.py"], symbols={}, git_metadata={})

        assert is_stale(knowledge, repo_path) is True

    def test_stale_for_non_git_directory(self, tmp_path):
        (tmp_path / "readme.txt").write_text("hello")
        knowledge = RepositoryKnowledge(
            file_list=["readme.txt"], symbols={}, git_metadata={"top_commit": "deadbeef"}
        )

        assert is_stale(knowledge, tmp_path) is True

    def test_stale_when_stored_commit_empty_string(self, tmp_path):
        """RepositoryScanner stores '' when HEAD has no valid commit at scan time."""
        repo_path = _make_git_repo(tmp_path)
        knowledge = RepositoryKnowledge(
            file_list=["hello.py"], symbols={}, git_metadata={"top_commit": ""}
        )

        assert is_stale(knowledge, repo_path) is True
