from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from mentor.domain.shared.types import RecommendationStatus, Severity
from pydantic import BaseModel, Field


class Finding(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    file_path: str | None = None
    range: dict | None = None
    description: str
    severity: Severity = Severity.Hint
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Recommendation(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    title: str
    description: str
    severity: Severity = Severity.Hint
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    finding_ids: list[UUID] = Field(default_factory=list)
    status: RecommendationStatus = RecommendationStatus.Open
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PatchProposal(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    changes: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    related_id: UUID | None = None
    status: RecommendationStatus = RecommendationStatus.Proposed
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class VerificationResult(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    passed: bool
    errors: list[str] = Field(default_factory=list)
    duration: float | None = None
    commit_id: str | None = None
    completed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
