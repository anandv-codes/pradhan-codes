from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class RepositoryKnowledge(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    file_list: list[str] = Field(default_factory=list)
    symbols: dict[str, list[str]] = Field(default_factory=dict)
    git_metadata: dict[str, str] = Field(default_factory=dict)
