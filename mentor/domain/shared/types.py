from __future__ import annotations

from enum import StrEnum
from typing import NewType
from uuid import UUID

ID = NewType("ID", UUID)


class Severity(StrEnum):
    Hint = "Hint"
    Warning = "Warning"
    Error = "Error"


class RecommendationStatus(StrEnum):
    Open = "Open"
    Accepted = "Accepted"
    Closed = "Closed"
    Proposed = "Proposed"
    Applied = "Applied"
    Rejected = "Rejected"
