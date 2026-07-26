from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ReviewRequest(BaseModel):
    context: Any | None = None


class ExplainRequest(BaseModel):
    context: Any | None = None
    symbol: str


class RefactorRequest(BaseModel):
    context: Any | None = None
    target: str
