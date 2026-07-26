from pathlib import Path

from git import Repo
from mentor.domain.recommendation.models import PatchProposal
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository
from mentor.presentation import cli
from typer.testing import CliRunner

runner = CliRunner()


def make_repo(path: Path) -> Repo:
    repo = Repo.init(path)
    (path / "hello.txt").write_text("hello\n", encoding="utf-8")
    repo.index.add(["hello.txt"])
    repo.index.commit("initial")
    return repo


def test_apply_declined_does_not_modify_repository(tmp_path: Path, monkeypatch) -> None:
    repo_path = tmp_path / "repo"
    make_repo(repo_path)
    database = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    patch = PatchProposal(
        changes="""*** Begin Patch
*** Update File: hello.txt
@@
-hello
+changed
""",
        description="Change greeting",
    )
    database.save_artifact(patch)
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda: database)

    result = runner.invoke(
        cli.app,
        ["apply", "--artifact", str(patch.id), "--repo", str(repo_path)],
        input="n\n",
    )

    assert result.exit_code == 0
    assert "Aborted by user" in result.stdout
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"
    assert len(list(repo_path.glob(".git/refs/heads/mentor/patch/*"))) == 0


def test_apply_then_undo_changes_and_restores_repository(tmp_path: Path, monkeypatch) -> None:
    repo_path = tmp_path / "repo"
    repo = make_repo(repo_path)
    initial_commit = repo.head.commit.hexsha
    database = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    patch = PatchProposal(
        changes="""*** Begin Patch
*** Update File: hello.txt
@@
-hello
+changed
""",
        description="Change greeting",
    )
    database.save_artifact(patch)
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda: database)

    applied = runner.invoke(
        cli.app,
        ["apply", "--artifact", str(patch.id), "--repo", str(repo_path), "--yes"],
    )

    assert applied.exit_code == 0
    assert "Patch applied successfully" in applied.stdout
    assert "changed" in (repo_path / "hello.txt").read_text(encoding="utf-8")
    verification_results = database.list_artifacts("VerificationResult", limit=10)
    assert len(verification_results) == 1
    assert verification_results[0].passed is True
    assert verification_results[0].commit_id is not None

    undone = runner.invoke(cli.app, ["undo", "--repo", str(repo_path)])

    assert undone.exit_code == 0
    assert "Reverted last commit" in undone.stdout
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"
    assert Repo(repo_path).head.commit.hexsha == initial_commit


def test_failed_apply_does_not_reset_initial_commit(tmp_path: Path, monkeypatch) -> None:
    repo_path = tmp_path / "repo"
    repo = make_repo(repo_path)
    initial_commit = repo.head.commit.hexsha
    database = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    patch = PatchProposal(
        changes="""*** Begin Patch
*** Update File: hello.txt
@@
-missing
+changed
""",
        description="Invalid patch",
    )
    database.save_artifact(patch)
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda: database)

    result = runner.invoke(
        cli.app,
        ["apply", "--artifact", str(patch.id), "--repo", str(repo_path), "--yes"],
    )

    assert result.exit_code == 0
    assert "Apply failed" in result.stdout
    assert Repo(repo_path).head.commit.hexsha == initial_commit
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"
