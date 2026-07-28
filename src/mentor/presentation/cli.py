import asyncio
import json

import typer

from mentor.application.dto.orchestrator_dtos import ExplainRequest
from mentor.application.models.provider import create_provider
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.application.repository.artifact_registry import list_registered_types
from mentor.application.session_manager import SessionManager
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.recommendation.models import PatchProposal, VerificationResult
from mentor.execution.diff_applier import DiffApplier
from mentor.execution.git_executor import GitExecutor
from mentor.execution.real_patch_applier import RealPatchApplier
from mentor.execution.verifier import Verifier
from mentor.infrastructure.logging_setup import init_logging
from mentor.infrastructure.settings import Settings
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository

app = typer.Typer(help="AI Software Engineering Mentor CLI")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    session: str | None = typer.Option(None, "--session", help="Resume a MentorSession by id"),
) -> None:
    """Initialize shared runtime objects and optionally resume a session."""
    settings = Settings()
    init_logging(settings)
    repo = SQLiteSessionRepository(settings.db_path)
    # attach common objects to context for commands to use
    ctx.obj = {"session": session, "settings": settings, "repo": repo}


@app.command()
def ingest(ctx: typer.Context, path: str = ".") -> None:
    """Ingest and index a repository."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        repo = ctx.obj.get("repo") if ctx.obj else SQLiteSessionRepository(settings.db_path)
        mgr = SessionManager(repository=repo)
        if ctx.obj and ctx.obj.get("session"):
            session_id = ctx.obj["session"]
            mgr.resume_session(session_id)
            typer.echo(f"Resumed session {session_id}")
        else:
            session_id = mgr.create_session()
            typer.echo(f"Created session {session_id}")
    except Exception as e:
        typer.echo(f"Ingest failed: {e}")


def _repo_from_ctx(ctx: typer.Context) -> SQLiteSessionRepository:
    """Return the SQLiteSessionRepository from the Typer context, or create one
    from the settings db_path if the context does not carry one yet (e.g.
    when a command is invoked without the main callback in tests).
    """
    repo = ctx.obj.get("repo") if ctx.obj else None
    if repo is not None:
        return repo  # type: ignore[return-value]
    settings = ctx.obj.get("settings") if ctx.obj else Settings()
    return SQLiteSessionRepository(settings.db_path)


@app.command()
def analyze(
    ctx: typer.Context,
    repo_path: str = typer.Option(".", "--repo", "-r", help="Path to the repository to analyse"),
) -> None:
    """Run a repository analysis workflow for the active session."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        provider = create_provider(settings)
        repo = _repo_from_ctx(ctx)
        orch = Orchestrator(provider=provider, settings=settings, session_repo=repo)
        context = {"workspace": {"path": repo_path}}
        out = asyncio.run(orch.run_review(
            TaskContext(
                cli_args=context, config_snapshot={}, workspace_snapshot={"path": repo_path}
            ),
            session_id=ctx.obj.get("session") if ctx.obj else None,
        ))
        typer.echo(f"Analysis complete.\n{out}")
    except Exception as e:
        typer.echo(f"Analyze failed: {e}")


@app.command()
def review(
    ctx: typer.Context,
    repo_path: str = typer.Option(".", "--repo", "-r", help="Path to the repository to review"),
) -> None:
    """Run an engineering review of the repository for the active session."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        provider = create_provider(settings)
        repo = _repo_from_ctx(ctx)
        orch = Orchestrator(provider=provider, settings=settings, session_repo=repo)
        tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={"path": repo_path})
        out = asyncio.run(orch.run_review(tc, session_id=ctx.obj.get("session") if ctx.obj else None))
        typer.echo(f"Review complete.\n{out}")
    except Exception as e:
        typer.echo(f"Review failed: {e}")


@app.command("list-artifacts")
def list_artifacts(
    ctx: typer.Context,
    type: str | None = typer.Option(None, "--type", "-t", help="Filter by artifact type name"),
    limit: int = typer.Option(100, "--limit", "-n", help="Max number of artifacts to list"),
    offset: int = typer.Option(0, "--offset", help="Result offset"),
) -> None:
    """List stored artifacts, optionally filtered by type."""
    repo = _repo_from_ctx(ctx)
    try:
        artifacts = repo.list_artifacts(type, limit=limit, offset=offset)
        for a in artifacts:
            try:
                payload = a.model_dump()
            except Exception:
                payload = {"raw": str(a)}
            out = {
                "id": getattr(a, "id", None),
                "type": getattr(a, "type", None),
                "payload": payload,
            }
            typer.echo(json.dumps(out, indent=2))
    except Exception as e:
        typer.echo(f"list-artifacts failed: {e}")


@app.command("show-artifact")
def show_artifact(ctx: typer.Context, artifact_id: str) -> None:
    """Show a single artifact payload by id."""
    repo = _repo_from_ctx(ctx)
    try:
        a = repo.get_artifact(artifact_id)
        if not a:
            typer.echo(f"Artifact {artifact_id} not found")
            return
        try:
            typer.echo(a.model_dump_json(indent=2))
        except Exception:
            typer.echo(json.dumps(a.model_dump(), indent=2))
    except Exception as e:
        typer.echo(f"show-artifact failed: {e}")


@app.command("list-session-artifacts")
def list_session_artifacts(
    ctx: typer.Context,
    session_id: str | None = typer.Option(
        None, "--session", "-s", help="Session id (defaults to current context)"
    ),
) -> None:
    """List artifacts linked to a MentorSession."""
    sid = session_id or (ctx.obj.get("session") if ctx.obj else None)
    if not sid:
        typer.echo("No session id provided and no session in context")
        return
    repo = _repo_from_ctx(ctx)
    try:
        arts = repo.list_artifacts_by_session(sid)
        for a in arts:
            try:
                payload = a.model_dump()
            except Exception:
                payload = {"raw": str(a)}
            out = {
                "id": getattr(a, "id", None),
                "type": getattr(a, "type", None),
                "payload": payload,
            }
            typer.echo(json.dumps(out, indent=2))
    except Exception as e:
        typer.echo(f"list-session-artifacts failed: {e}")


@app.command("list-registered-artifacts")
def list_registered_artifacts() -> None:
    """List artifact types currently registered in the runtime registry."""
    try:
        names = list_registered_types()
        for n in names:
            typer.echo(n)
        if not names:
            typer.echo("(no registered artifact types found)")
    except Exception as e:
        typer.echo(f"list-registered-artifacts failed: {e}")


@app.command()
def explain(ctx: typer.Context, symbol: str) -> None:
    """Explain a symbol, concept, or recommendation for the active context."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        provider = create_provider(settings)
        repo = _repo_from_ctx(ctx)
        orch = Orchestrator(provider=provider, settings=settings, session_repo=repo)
        req = ExplainRequest(context=ctx.obj or {}, symbol=symbol)
        out = asyncio.run(orch.run_explain(req, session_id=ctx.obj.get("session") if ctx.obj else None))
        typer.echo(f"Explanation for {symbol}:\n{out}")
    except Exception as e:
        typer.echo(f"Explain failed: {e}")


@app.command()
def suggest(
    ctx: typer.Context,
    repo_path: str = typer.Option(".", "--repo", "-r", help="Path to the repository to analyse"),
) -> None:
    """Suggest engineering improvements for the active repository context."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        provider = create_provider(settings)
        repo = _repo_from_ctx(ctx)
        orch = Orchestrator(provider=provider, settings=settings, session_repo=repo)
        tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={"path": repo_path})
        out = asyncio.run(orch.run_review(tc, session_id=ctx.obj.get("session") if ctx.obj else None))
        typer.echo(f"Suggestions ready.\n{out}")
    except Exception as e:
        typer.echo(f"Suggest failed: {e}")


@app.command()
def refactor(
    ctx: typer.Context,
    target: str = typer.Argument(..., help="Symbol or module to refactor"),
    repo_path: str = typer.Option(".", "--repo", "-r", help="Path to the repository"),
) -> None:
    """Propose a guided refactor for a target symbol or module."""
    try:
        settings = ctx.obj.get("settings") if ctx.obj else Settings()
        provider = create_provider(settings)
        repo = _repo_from_ctx(ctx)
        orch = Orchestrator(provider=provider, settings=settings, session_repo=repo)
        tc = TaskContext(
            cli_args={"target": target},
            config_snapshot={},
            workspace_snapshot={"path": repo_path},
        )
        out = asyncio.run(orch.run_refactor(
            tc, target=target, session_id=ctx.obj.get("session") if ctx.obj else None
        ))
        typer.echo(f"Refactor proposal for {target}:\n{out}")
    except Exception as e:
        typer.echo(f"Refactor failed: {e}")


def _files_affected(changes: str) -> list[str]:
    """Best-effort extraction of file paths touched by a patch's diff text."""
    files: list[str] = []
    for line in (changes or "").splitlines():
        if line.startswith("*** Update File:") or line.startswith("*** Add File:"):
            files.append(line.split(":", 1)[1].strip())
        elif line.startswith("+++ b/"):
            files.append(line[len("+++ b/") :].strip())
    # dedupe while preserving order
    seen: set[str] = set()
    unique = []
    for f in files:
        if f not in seen:
            seen.add(f)
            unique.append(f)
    return unique


@app.command()
def apply(
    ctx: typer.Context,
    artifact_id: str | None = typer.Option(
        None, "--artifact", "-a", help="PatchProposal id to apply"
    ),
    repo_path: str | None = typer.Option(
        None, "--repo", "-r", help="Repository path to apply patch"
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Apply an approved patch proposal. Prompts for confirmation unless `--yes` is passed."""
    repo = _repo_from_ctx(ctx)
    # find patch proposal
    patch: PatchProposal | None = None
    if artifact_id:
        found = repo.get_artifact(artifact_id)
        if isinstance(found, PatchProposal):
            patch = found
    else:
        # pick most recent PatchProposal
        arts = repo.list_artifacts("PatchProposal", limit=1, offset=0)
        if arts and isinstance(arts[0], PatchProposal):
            patch = arts[0]

    if not patch:
        typer.echo("No PatchProposal found to apply")
        return

    target_repo = repo_path or "."
    if not yes:
        files = _files_affected(patch.changes)
        typer.echo(f"Problem/Why: {patch.description}")
        typer.echo("Trade-offs: applying this patch will modify the files below and commit.")
        typer.echo(f"Files affected: {', '.join(files) if files else '(unable to determine)'}")
        confirm = typer.confirm(f"Apply patch {patch.id} to {target_repo}?")
        if not confirm:
            typer.echo("Aborted by user")
            return

    # apply patch: use RealPatchApplier if patch appears to be in the simplified test format.
    # A Verifier is injected so the resulting VerificationResult reflects whether the
    # target repo's tests still pass after applying, not just whether `git apply` succeeded.
    vr: VerificationResult
    verifier = Verifier()
    if patch.changes.strip().startswith("*** Begin Patch"):
        rpa = RealPatchApplier(diff_applier=DiffApplier(verifier=verifier))
        vr = rpa.apply_patch(target_repo, patch, dry_run=False)
    else:
        da = DiffApplier(verifier=verifier)
        vr = da.apply_patch(target_repo, patch, dry_run=False)

    # persist verification result and link artifacts to the session
    try:
        repo.save_artifact(vr)
        sid = ctx.obj.get("session") if ctx.obj else None
        if sid:
            repo.link_artifact_to_session(str(vr.id), sid)
            repo.link_artifact_to_session(str(patch.id), sid)
    except Exception:
        pass

    if not vr.passed:
        typer.echo(f"Apply failed: {vr.errors}")
        # Roll back only when the applier reports that it created a commit.
        # A failed dry-run does not create a commit, and resetting HEAD then
        # would incorrectly remove the repository's previous commit.
        if vr.commit_id:
            try:
                ge = GitExecutor()
                ge.revert_last_commit(target_repo, hard=True)
                typer.echo("Rolled back last commit")
            except Exception:
                typer.echo("Rollback failed; manual intervention required")
        return

    typer.echo(f"Patch applied successfully. commit={vr.commit_id}")


@app.command()
def undo(
    ctx: typer.Context,
    repo_path: str | None = typer.Option(None, "--repo", "-r", help="Repository path"),
) -> None:
    """Undo the most recently applied patch by reverting the last commit."""
    target_repo = repo_path or "."
    try:
        ge = GitExecutor()
        ge.revert_last_commit(target_repo, hard=True)
        typer.echo("Reverted last commit")
    except Exception as e:
        typer.echo(f"Undo failed: {e}")


def run() -> None:
    app()


if __name__ == "__main__":
    run()
