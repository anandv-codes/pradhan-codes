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
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda *_: database)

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
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda *_: database)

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
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda *_: database)

    result = runner.invoke(
        cli.app,
        ["apply", "--artifact", str(patch.id), "--repo", str(repo_path), "--yes"],
    )

    assert result.exit_code == 0
    assert "Apply failed" in result.stdout
    assert Repo(repo_path).head.commit.hexsha == initial_commit
    assert (repo_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"


def test_apply_that_breaks_tests_is_rolled_back(tmp_path: Path, monkeypatch) -> None:
    """A patch that applies cleanly but breaks the target repo's own test suite
    must be treated as a failed apply and rolled back, not just reported as
    a successful `git apply`.
    """
    repo_path = tmp_path / "repo"
    repo = Repo.init(repo_path)
    (repo_path / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    tests_dir = repo_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        encoding="utf-8",
    )
    repo.index.add(["calc.py", "tests/test_calc.py"])
    repo.index.commit("initial")
    initial_commit = repo.head.commit.hexsha

    database = SQLiteSessionRepository(str(tmp_path / "mentor.db"))
    patch = PatchProposal(
        changes="""*** Begin Patch
*** Update File: calc.py
@@
-    return a + b
+    return a - b
""",
        description="Break addition",
    )
    database.save_artifact(patch)
    monkeypatch.setattr(cli, "SQLiteSessionRepository", lambda *_: database)

    result = runner.invoke(
        cli.app,
        ["apply", "--artifact", str(patch.id), "--repo", str(repo_path), "--yes"],
    )

    assert result.exit_code == 0
    assert "Apply failed" in result.stdout
    assert "Rolled back last commit" in result.stdout
    assert Repo(repo_path).head.commit.hexsha == initial_commit
    assert "return a + b" in (repo_path / "calc.py").read_text(encoding="utf-8")

    verification_results = database.list_artifacts("VerificationResult", limit=10)
    assert len(verification_results) == 1
    assert verification_results[0].passed is False
    assert verification_results[0].commit_id is not None


def test_analyze_and_suggest_return_workflow_output(monkeypatch) -> None:
    class DummyOrchestrator:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def run_review(self, *args, **kwargs):
            return "review output"

    monkeypatch.setattr(cli, "Orchestrator", DummyOrchestrator)

    analyze_result = runner.invoke(cli.app, ["analyze"])
    suggest_result = runner.invoke(cli.app, ["suggest"])

    assert analyze_result.exit_code == 0
    assert "review output" in analyze_result.stdout
    assert suggest_result.exit_code == 0
    assert "review output" in suggest_result.stdout


def test_analyze_reports_clear_error_for_unknown_provider(monkeypatch) -> None:
    """A misconfigured MODEL_PROVIDER must surface as a clean 'Analyze failed'
    message, not an unhandled crash - provider construction happens before any
    reasoning work starts.
    """
    monkeypatch.setenv("MODEL_PROVIDER", "not-a-real-provider")

    result = runner.invoke(cli.app, ["analyze"])

    assert result.exit_code == 0
    assert "Analyze failed" in result.stdout
    assert "not-a-real-provider" in result.stdout


def test_analyze_with_repo_path_scans_correct_directory(tmp_path: Path, monkeypatch) -> None:
    """mentor analyze --repo <path> must pass the given path to the orchestrator
    so the repository scanner targets the right directory, not the default '.'.
    """
    scanned_paths: list[str] = []

    class TrackingOrchestrator:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def run_review(self, context, session_id=None):
            from mentor.domain.engineering_task.models import TaskContext

            if isinstance(context, TaskContext):
                scanned_paths.append(context.workspace_snapshot.get("path", ""))
            return "review output"

    monkeypatch.setattr(cli, "Orchestrator", TrackingOrchestrator)

    result = runner.invoke(cli.app, ["analyze", "--repo", str(tmp_path)])

    assert result.exit_code == 0
    assert str(tmp_path) in scanned_paths


def test_ingest_reports_created_or_resumed_session() -> None:
    result = runner.invoke(cli.app, ["ingest"])

    assert result.exit_code == 0
    assert "session" in result.stdout.lower()


def test_help_lists_documented_commands() -> None:
    result = runner.invoke(cli.app, ["--help"])

    assert result.exit_code == 0
    documented_commands = [
        "ingest",
        "analyze",
        "review",
        "explain",
        "suggest",
        "refactor",
        "apply",
        "undo",
    ]
    for command in documented_commands:
        assert command in result.stdout
