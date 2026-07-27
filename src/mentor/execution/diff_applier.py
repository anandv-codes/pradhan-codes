from __future__ import annotations

import subprocess
from pathlib import Path

from mentor.domain.recommendation.models import PatchProposal, VerificationResult
from mentor.execution.git_executor import GitExecutor
from mentor.execution.verifier import Verifier


class DiffApplier:
    """Apply unified diffs to a repository using `git apply`.

    Provides a `dry_run` mode to check whether the patch applies cleanly before
    performing the actual apply and commit. When a `Verifier` is supplied, a
    successful apply is followed by running it against the repository so the
    returned `VerificationResult` reflects whether the codebase still works,
    not just whether the diff applied cleanly.
    """

    def __init__(
        self,
        git_executor: GitExecutor | None = None,
        verifier: Verifier | None = None,
    ) -> None:
        self.git = git_executor or GitExecutor()
        self.verifier = verifier

    def _run(self, cmd: list[str], cwd: str, input_data: str | None = None) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                cmd, cwd=cwd, input=input_data, capture_output=True, text=True, check=False
            )
            ok = proc.returncode == 0
            out = proc.stdout + "\n" + proc.stderr
            return ok, out
        except Exception as e:
            return False, str(e)

    def apply_patch(
        self, repo_path: str, patch: PatchProposal, branch: str | None = None, dry_run: bool = True
    ) -> VerificationResult:
        bid = str(patch.id)
        branch_name = branch or f"mentor/patch/{bid[:8]}"
        # create branch
        self.git.create_branch(repo_path, branch_name)

        # write patch temp file (normalize to LF endings to avoid corrupt-patch
        # issues on Windows)
        patches_dir = Path(repo_path) / "applied_patches"
        patches_dir.mkdir(parents=True, exist_ok=True)
        patch_file = patches_dir / f"{bid}.patch"
        normalized = (patch.changes or "").replace("\r\n", "\n").replace("\r", "\n")
        patch_file.write_bytes(normalized.encode("utf-8"))

        # Dry-run check
        ok, out = self._run(["git", "apply", "--check", str(patch_file)], cwd=repo_path)
        # If initial check fails, try a more permissive unidiff-zero mode
        if not ok:
            ok2, out2 = self._run(
                ["git", "apply", "--unidiff-zero", "--check", str(patch_file)],
                cwd=repo_path,
            )
            if ok2:
                ok = True
                out = out2

        # As a final fallback try applying the patch via stdin which sometimes
        # succeeds when file-based apply reports 'corrupt patch'
        if not ok:
            ok3, out3 = self._run(
                ["git", "apply", "--unidiff-zero", "--check", "-"],
                cwd=repo_path,
                input_data=normalized,
            )
            if not ok3:
                # try without unidiff-zero
                ok4, out4 = self._run(
                    ["git", "apply", "--check", "-"], cwd=repo_path, input_data=normalized
                )
                if ok4:
                    ok = True
                    out = out4
                else:
                    out = out + "\n" + out2 + "\n" + out3 + "\n" + out4
            else:
                ok = True
                out = out3

        if not ok:
            return VerificationResult(passed=False, errors=[out], duration=0.0)

        if dry_run:
            return VerificationResult(passed=True, errors=[], duration=0.0)

        # Apply the patch
        ok2, out2 = self._run(["git", "apply", str(patch_file)], cwd=repo_path)
        if not ok2:
            # try permissive mode
            ok3, out3 = self._run(
                ["git", "apply", "--unidiff-zero", str(patch_file)], cwd=repo_path
            )
            if not ok3:
                # try applying via stdin as last resort
                ok4, out4 = self._run(
                    ["git", "apply", "--unidiff-zero", "-"], cwd=repo_path, input_data=normalized
                )
                if not ok4:
                    return VerificationResult(
                        passed=False, errors=[out2 + "\n" + out3 + "\n" + out4], duration=0.0
                    )

        # Commit all changes and return commit id
        message = f"Apply patch proposal {bid} (applied)"
        commit_id = self.git.commit_all(repo_path, message)

        if self.verifier is None:
            return VerificationResult(passed=True, errors=[], duration=0.0, commit_id=commit_id)

        # A commit now exists, so verification failure must still report the
        # commit id: the caller (CLI apply command) uses its presence to decide
        # whether to roll back.
        verification = self.verifier.verify(repo_path)
        return VerificationResult(
            passed=verification.passed,
            errors=verification.errors,
            duration=verification.duration,
            commit_id=commit_id,
        )
