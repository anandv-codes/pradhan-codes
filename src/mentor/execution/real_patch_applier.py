from __future__ import annotations

from pathlib import Path

from mentor.domain.recommendation.models import PatchProposal, VerificationResult
from mentor.execution.diff_applier import DiffApplier
from mentor.execution.verifier import Verifier


class RealPatchApplier:
    """Accepts the simplified patch format used in tests ("*** Begin Patch" /
    "*** Update File: <path>" with @@ hunks) and converts it to a unified diff
    that `git apply` accepts, then delegates to `DiffApplier`.
    """

    def __init__(
        self,
        diff_applier: DiffApplier | None = None,
        verifier: Verifier | None = None,
    ) -> None:
        # `verifier` is only used when `diff_applier` isn't supplied directly;
        # an explicitly-provided `diff_applier` already owns its own verifier.
        self.diff_applier = diff_applier or DiffApplier(verifier=verifier)

    def _to_unified(self, repo_path: str, text: str) -> str:
        lines = text.splitlines()
        out_lines: list[str] = []
        current_file: str | None = None
        hunks: list[list[str]] = []
        in_hunk = False
        # collect hunks per file
        for ln in lines:
            if ln.startswith("*** Update File:"):
                parts = ln.split(":", 1)
                if len(parts) > 1:
                    # flush previous file hunks
                    if current_file and hunks:
                        out_lines.extend(self._render_file_patch(repo_path, current_file, hunks))
                    current_file = parts[1].strip()
                    hunks = []
                    in_hunk = False
                continue
            if ln.startswith("@@"):
                # start a new hunk collector
                hunks.append([])
                in_hunk = True
                continue
            if in_hunk and (ln.startswith("-") or ln.startswith("+") or ln.startswith(" ")):
                if not hunks:
                    hunks.append([])
                hunks[-1].append(ln)
                continue
            # ignore other lines like '*** Begin Patch'

        # flush last file
        if current_file and hunks:
            out_lines.extend(self._render_file_patch(repo_path, current_file, hunks))

        return "\n".join(out_lines) + "\n"

    def _render_file_patch(
        self,
        repo_path: str,
        current_file: str,
        hunks: list[list[str]],
    ) -> list[str]:
        parts: list[str] = []
        parts.append(f"--- a/{current_file}")
        parts.append(f"+++ b/{current_file}")
        target = Path(repo_path) / current_file
        try:
            content_lines = target.read_text(encoding="utf-8").splitlines()
        except Exception:
            content_lines = []

        for h in hunks:
            # compute old and new sequences
            old_seq = [ln[1:] for ln in h if ln.startswith("-") or ln.startswith(" ")]
            new_seq = [ln[1:] for ln in h if ln.startswith("+") or ln.startswith(" ")]

            # find old_seq in content_lines
            old_start = 1
            old_count = len(old_seq)
            new_start = 1
            new_count = len(new_seq)
            if old_seq:
                found = False
                for i in range(0, max(0, len(content_lines) - len(old_seq) + 1)):
                    if content_lines[i : i + len(old_seq)] == old_seq:
                        old_start = i + 1
                        new_start = old_start
                        found = True
                        break
                if not found:
                    old_start = 1

            parts.append(f"@@ -{old_start},{old_count} +{new_start},{new_count} @@")
            parts.extend(h)

        return parts

    def apply_patch(
        self,
        repo_path: str,
        patch: PatchProposal,
        branch: str | None = None,
        dry_run: bool = True,
    ) -> VerificationResult:
        unified = self._to_unified(repo_path, patch.changes or "")
        desc = getattr(patch, "description", "converted patch")
        p2 = PatchProposal(changes=unified, description=desc)
        return self.diff_applier.apply_patch(repo_path, p2, branch=branch, dry_run=dry_run)
