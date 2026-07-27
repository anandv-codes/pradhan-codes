from __future__ import annotations

import subprocess
import time
from pathlib import Path

from mentor.domain.recommendation.models import VerificationResult

# pytest's exit code when it collected zero tests. A target repo that simply
# has no tests yet is not "broken" - treat this as nothing-to-verify rather
# than a verification failure.
PYTEST_NO_TESTS_COLLECTED = 5


class Verifier:
    """Runs verification commands (tests and linters) in a target repository and
    returns a `VerificationResult` summarizing success/failure and captured errors.
    """

    def __init__(
        self,
        test_cmd: list[str] | None = None,
        lint_cmd: list[str] | None = None,
    ) -> None:
        # default to running pytest via python -m to avoid relying on `uv` in target repo
        # use the running Python interpreter to run pytest for reliability
        import sys

        self.test_cmd = test_cmd or [sys.executable, "-m", "pytest", "-q"]
        # lint command optional; many test environments may not have ruff installed
        self.lint_cmd = lint_cmd

    def _run_cmd(self, cmd: list[str], cwd: str) -> tuple[int, str, float]:
        start = time.time()
        try:
            proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
            duration = time.time() - start
            output = proc.stdout + "\n" + proc.stderr
            return proc.returncode, output, duration
        except Exception as e:
            duration = time.time() - start
            return 1, str(e), duration

    def verify(self, repo_path: str) -> VerificationResult:
        repo_dir = Path(repo_path)
        start = time.time()
        errors: list[str] = []
        passed_all = True

        # Run tests
        returncode, out, dur = self._run_cmd(self.test_cmd, cwd=str(repo_dir))
        if returncode == PYTEST_NO_TESTS_COLLECTED:
            pass
        elif returncode != 0:
            passed_all = False
            errors.append(f"tests failed:\n{out}")

        # Optionally run linter
        if self.lint_cmd:
            lint_returncode, out2, dur2 = self._run_cmd(self.lint_cmd, cwd=str(repo_dir))
            if lint_returncode != 0:
                passed_all = False
                errors.append(f"lint failed:\n{out2}")
            dur += dur2

        total_dur = time.time() - start
        return VerificationResult(passed=passed_all, errors=errors, duration=total_dur)
