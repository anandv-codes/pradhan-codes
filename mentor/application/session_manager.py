from __future__ import annotations

from uuid import UUID

from mentor.domain.engineering_task.models import EngineeringTask
from mentor.domain.mentor_session.models import MentorSession, SessionWorkspace


class SessionManager:
    """In-memory SessionManager for Phase 0.

    Responsibilities:
    - create and store MentorSession objects in-memory
    - resume existing sessions by id
    - create EngineeringTask objects tied to a session
    This is intentionally simple and in-memory; a persistence layer
    will be added in Task 11 (SQLite).
    """

    def __init__(self) -> None:
        self._sessions: dict[UUID, MentorSession] = {}

    def create_session(self) -> str:
        session = MentorSession()
        self._sessions[session.id] = session
        return str(session.id)

    def resume_session(self, session_id: str) -> MentorSession:
        key = UUID(session_id)
        session = self._sessions.get(key)
        if session is None:
            raise KeyError(f"Session {session_id} not found")
        return session

    def create_task(self, session_id: str, input_args: dict) -> EngineeringTask:
        session = self.resume_session(session_id)
        task = EngineeringTask(input_args=input_args)
        # attach task id to session
        session.task_ids.append(task.id)
        return task

    def get_session_workspace(self, session_id: str) -> SessionWorkspace:
        session = self.resume_session(session_id)
        return session.workspace

