from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class TaskContext(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    trace_id: UUID = Field(default_factory=uuid4)
    cli_args: dict[str, Any] = Field(default_factory=dict)
    config_snapshot: dict[str, Any] = Field(default_factory=dict)
    workspace_snapshot: dict[str, Any] = Field(default_factory=dict)


class EngineeringTask(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    input_args: dict[str, Any] = Field(default_factory=dict)
    findings: list[UUID] = Field(default_factory=list)
    recommendations: list[UUID] = Field(default_factory=list)
    insights: list[UUID] = Field(default_factory=list)
    patch_proposals: list[UUID] = Field(default_factory=list)
    repository_knowledge: list[UUID] = Field(default_factory=list)
