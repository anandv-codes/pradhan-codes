from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class SessionWorkspace(BaseModel):
    findings: list[UUID] = Field(default_factory=list)
    insights: list[UUID] = Field(default_factory=list)
    recommendations: list[UUID] = Field(default_factory=list)
    repository_knowledge_ids: list[UUID] = Field(default_factory=list)


class MentorSession(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    task_ids: list[UUID] = Field(default_factory=list)
    workspace: SessionWorkspace = Field(default_factory=SessionWorkspace)
