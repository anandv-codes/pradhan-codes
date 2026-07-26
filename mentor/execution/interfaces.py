from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol

from mentor.domain.recommendation.models import PatchProposal, VerificationResult


class ExecutionModule(ABC):
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError()


class GitExecutorInterface(Protocol):
    def create_branch(self, repo_path: str, branch: str) -> None:
        ...

    def commit_file(self, repo_path: str, file_path: str, content: str, message: str) -> None:
        ...

    def revert_last_commit(self, repo_path: str) -> None:
        ...


class PatchApplierInterface(Protocol):
    def apply_patch(
        self, repo_path: str, patch: PatchProposal, branch: str | None = None
    ) -> VerificationResult:
        ...
