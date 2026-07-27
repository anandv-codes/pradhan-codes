from __future__ import annotations

from pydantic import BaseModel

from mentor.application.repository.session_repository import SessionRepository
from mentor.domain.engineering_task.models import EngineeringTask
from mentor.domain.mentor_session.models import MentorSession


class InMemorySessionRepository(SessionRepository):
    def __init__(self) -> None:
        self.sessions: dict[str, MentorSession] = {}
        self.tasks: dict[str, EngineeringTask] = {}
        self.artifacts: dict[str, BaseModel] = {}
        self.session_map: dict[str, set[str]] = {}

    def save_session(self, session: MentorSession) -> None:
        self.sessions[str(session.id)] = session

    def load_session(self, session_id: str) -> MentorSession | None:
        return self.sessions.get(session_id)

    def save_task(self, task: EngineeringTask) -> None:
        self.tasks[str(task.id)] = task

    def load_task(self, task_id: str) -> EngineeringTask | None:
        return self.tasks.get(task_id)

    def save_artifact(self, artifact: BaseModel) -> None:
        aid = getattr(artifact, "id", None)
        if aid is None:
            return
        self.artifacts[str(aid)] = artifact

    def get_artifact(self, artifact_id: str) -> BaseModel | None:
        return self.artifacts.get(artifact_id)

    def list_artifacts(
        self,
        type_name: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BaseModel]:
        vals = list(self.artifacts.values())
        if type_name:
            vals = [v for v in vals if v.__class__.__name__ == type_name]
        return vals[offset : offset + limit]

    def link_artifact_to_session(self, artifact_id: str, session_id: str) -> None:
        if session_id not in self.session_map:
            self.session_map[session_id] = set()
        self.session_map[session_id].add(artifact_id)

    def list_artifacts_by_session(self, session_id: str) -> list[BaseModel]:
        ids = self.session_map.get(session_id, set())
        results: list[BaseModel] = []
        for i in ids:
            art = self.get_artifact(i)
            if art:
                results.append(art)
        return results
