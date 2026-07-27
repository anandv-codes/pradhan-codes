from __future__ import annotations

from abc import ABC, abstractmethod

from mentor.domain.engineering_task.models import EngineeringTask
from mentor.domain.mentor_session.models import MentorSession
from pydantic import BaseModel


class SessionRepository(ABC):
    @abstractmethod
    def save_session(self, session: MentorSession) -> None:
        raise NotImplementedError()

    @abstractmethod
    def load_session(self, session_id: str) -> MentorSession | None:
        raise NotImplementedError()

    @abstractmethod
    def save_task(self, task: EngineeringTask) -> None:
        raise NotImplementedError()

    @abstractmethod
    def load_task(self, task_id: str) -> EngineeringTask | None:
        raise NotImplementedError()

    @abstractmethod
    def save_artifact(self, artifact: BaseModel) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_artifact(self, artifact_id: str) -> BaseModel | None:
        raise NotImplementedError()

    @abstractmethod
    def list_artifacts(
        self,
        type_name: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BaseModel]:
        raise NotImplementedError()

    @abstractmethod
    def link_artifact_to_session(self, artifact_id: str, session_id: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def list_artifacts_by_session(self, session_id: str) -> list[BaseModel]:
        raise NotImplementedError()
