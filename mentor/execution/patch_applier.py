from __future__ import annotations

from pathlib import Path

from mentor.domain.recommendation.models import PatchProposal, VerificationResult
from mentor.execution.git_executor import GitExecutor
from mentor.execution.verifier import Verifier


class PatchApplier:
    """Safe patch applier: writes the patch to
    `applied_patches/<id>.patch` on a new branch and commits it.

    This avoids applying arbitrary diffs to files while still recording the proposal and
    allowing later manual application or verification.
    """

    def __init__(
        self, git_executor: GitExecutor | None = None, verifier: Verifier | None = None
    ) -> None:
        self.git = git_executor or GitExecutor()
        self.verifier = verifier

    def apply_patch(
        self, repo_path: str, patch: PatchProposal, branch: str | None = None
    ) -> VerificationResult:
        bid = str(patch.id)
        branch_name = branch or f"mentor/patch/{bid[:8]}"
        # create branch
        self.git.create_branch(repo_path, branch_name)

        # write patch file
        patches_dir = Path(repo_path) / "applied_patches"
        patches_dir.mkdir(parents=True, exist_ok=True)
        patch_file = patches_dir / f"{bid}.patch"
        patch_file.write_text(patch.changes or "", encoding="utf-8")

        # commit
        message = f"Apply patch proposal {bid} (record only)"
        content = patch_file.read_text(encoding="utf-8")
        self.git.commit_file(
            repo_path, str(patch_file.relative_to(repo_path)), content, message
        )

        # If a verifier was injected, run verification on the repo and return its result.
        if self.verifier:
            try:
                return self.verifier.verify(repo_path)
            except Exception as e:
                return VerificationResult(passed=False, errors=[str(e)], duration=0.0)

        # Otherwise return a VerificationResult indicating that the patch was recorded
        # (not executed)
        vr = VerificationResult(passed=True, errors=[], duration=0.0)
        return vr
