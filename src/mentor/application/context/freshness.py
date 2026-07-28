"""Repository-state freshness checks.

Provides a cheap way to decide whether a previously scanned
`RepositoryKnowledge` snapshot is still usable, or whether the repository has
moved on and a rescan is required.

LIMITATION (deliberate, revisit before relying on this for correctness-
critical decisions): freshness is based solely on the git HEAD commit sha.
It does NOT detect uncommitted or staged changes. A user who edits files
without committing will see a "fresh" (stale-negative) result even though
the working tree differs from the last scan. This is an intentional
simplification for now — see repo memory notes for the planned upgrade to
content-hash based staleness (hashing tracked+untracked file contents)
before this becomes a correctness concern (e.g. for MCP tool handoff where
external agents may act on outdated file contents).
"""

from __future__ import annotations

from pathlib import Path

from git import InvalidGitRepositoryError, Repo

from mentor.domain.repository.models import RepositoryKnowledge


def get_current_head_sha(repo_path: str | Path) -> str | None:
    """Return the current git HEAD commit sha for `repo_path`.

    Returns None if the path is not a git repository, or if HEAD has no
    valid commit yet (e.g. a freshly initialized repo with no commits).
    """
    try:
        repo = Repo(Path(repo_path).resolve())
    except InvalidGitRepositoryError:
        return None

    if not repo.head.is_valid():
        return None

    return repo.head.commit.hexsha


def is_stale(repo_knowledge: RepositoryKnowledge, repo_path: str | Path) -> bool:
    """Decide whether a stored `RepositoryKnowledge` snapshot should be treated
    as stale for `repo_path`.

    Returns True (rescan needed) when:
      - the repository has moved to a different commit than when scanned, or
      - either the current or stored commit sha is unavailable (non-git
        repository, or knowledge captured before any commits existed) —
        without a cheap fingerprint to compare, we cannot claim freshness.
    """
    current_sha = get_current_head_sha(repo_path)
    stored_sha = repo_knowledge.git_metadata.get("top_commit") or None

    if current_sha is None or stored_sha is None:
        return True

    return current_sha != stored_sha
