"""ContextBroker: session-aware repository-knowledge reuse decisions.

Stateless — constructed fresh per call site (same DI pattern as
`Orchestrator`), holding only a reference to the `SessionRepository`. Its
single responsibility in this phase is deciding whether a session's cached
`RepositoryKnowledge` can be reused for a task, or whether a fresh scan is
required. Wiring this into `Orchestrator`/workflows (so a rescan is actually
skipped) is a later, separate step.
"""

from __future__ import annotations

import structlog

from mentor.application.context.freshness import is_stale
from mentor.application.repository.session_repository import SessionRepository
from mentor.domain.mentor_session.models import MentorSession
from mentor.domain.repository.models import RepositoryKnowledge


class ContextBroker:
    """Assembles session-aware context, starting with repository-knowledge reuse."""

    def __init__(self, session_repo: SessionRepository) -> None:
        self.session_repo = session_repo
        self._logger = structlog.get_logger()

    def get_cached_repository_knowledge(
        self, session: MentorSession, repo_path: str
    ) -> RepositoryKnowledge | None:
        """Return the session's most recent `RepositoryKnowledge` if usable.

        Returns None (caller should rescan) when:
          - the session has no cached repository knowledge yet,
          - the referenced artifact cannot be loaded or is the wrong type
            (e.g. corrupted/partial persistence), or
          - the cached knowledge is stale relative to `repo_path`
            (see `application.context.freshness.is_stale`).
        """
        ids = session.workspace.repository_knowledge_ids
        if not ids:
            self._logger.debug(
                "context_broker.no_cached_repository_knowledge",
                session_id=str(session.id),
            )
            return None

        latest_id = ids[-1]
        artifact = self.session_repo.get_artifact(str(latest_id))

        if not isinstance(artifact, RepositoryKnowledge):
            self._logger.warning(
                "context_broker.cached_artifact_missing_or_wrong_type",
                session_id=str(session.id),
                artifact_id=str(latest_id),
            )
            return None

        if is_stale(artifact, repo_path):
            self._logger.info(
                "context_broker.repository_knowledge_stale",
                session_id=str(session.id),
                repo_path=repo_path,
            )
            return None

        self._logger.info(
            "context_broker.repository_knowledge_reused",
            session_id=str(session.id),
            repo_path=repo_path,
        )
        return artifact
