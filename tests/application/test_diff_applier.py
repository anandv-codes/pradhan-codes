from pathlib import Path

import pytest
from git import Repo

from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.diff_applier import DiffApplier


@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
def test_diff_applier_dry_run_and_apply(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    # create initial file and commit
    original = "hello\n"
    (repo_dir / "README.md").write_text(original)
    repo.index.add(["README.md"])
    repo.index.commit("initial")

    # modify file to generate a unified diff
    (repo_dir / "README.md").write_text("hello patched\n")
    # get diff vs HEAD
    diff_text = repo.git.diff()

    # revert working tree to original (so repo matches HEAD)
    (repo_dir / "README.md").write_text(original)

    p = PatchProposal(changes=diff_text, description="apply readme patch")

    da = DiffApplier()
    # dry-run should succeed and not change file
    vr = da.apply_patch(str(repo_dir), p, dry_run=True)
    assert vr.passed
    assert (repo_dir / "README.md").read_text() == original

    # apply for real
    vr2 = da.apply_patch(str(repo_dir), p, dry_run=False)
    assert vr2.passed
    # file content should now include patched line
    assert "patched" in (repo_dir / "README.md").read_text()
