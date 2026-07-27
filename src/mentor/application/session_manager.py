from __future__ import annotations

from uuid import UUID

from mentor.application.repository.session_repository import SessionRepository
from mentor.domain.engineering_task.models import EngineeringTask
from mentor.domain.mentor_session.models import MentorSession, SessionWorkspace


class SessionManager:
    """Session manager with optional SQLite persistence.

    When a `repository` is provided, sessions and tasks are written to the
    database immediately so they survive process restarts. The in-memory
    dict acts as a write-through cache so that repeated look-ups within the
    same process do not hit the database.

    When no `repository` is provided the manager is fully in-memory (the
    Phase 0 / test default).
    """

    def __init__(self, repository: SessionRepository | None = None) -> None:
        self._sessions: dict[UUID, MentorSession] = {}
        self._repository = repository

    def create_session(self) -> str:
        session = MentorSession()
        self._sessions[session.id] = session
        if self._repository is not None:
            self._repository.save_session(session)
        return str(session.id)

    def resume_session(self, session_id: str) -> MentorSession:
        key = UUID(session_id)
        session = self._sessions.get(key)
        if session is None and self._repository is not None:
            session = self._repository.load_session(session_id)
            if session is not None:
                self._sessions[session.id] = session
        if session is None:
            raise KeyError(f"Session {session_id} not found")
        return session

    def create_task(self, session_id: str, input_args: dict) -> EngineeringTask:
        session = self.resume_session(session_id)
        task = EngineeringTask(input_args=input_args, session_id=session.id)
        if task.id not in session.task_ids:
            session.task_ids.append(task.id)
        if self._repository is not None:
            self._repository.save_session(session)
        return task

    def get_session_workspace(self, session_id: str) -> SessionWorkspace:
        session = self.resume_session(session_id)
        return session.workspace
