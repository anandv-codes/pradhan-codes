from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EngineeringInsight(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    topic: str
    principles: list[str] = Field(default_factory=list)
    explanation: str
    examples: list[str] = Field(default_factory=list)
    tradeoffs: str | None = None
    related_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
