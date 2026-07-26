from pathlib import Path

from git import Repo
from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.real_patch_applier import RealPatchApplier


def test_real_patch_applier_dry_run(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    (repo_dir / "foo.txt").write_text("line1\n")
    repo.index.add(["foo.txt"])
    repo.index.commit("init")

    # create a patch that changes foo.txt
    patch_text = """*** Begin Patch
*** Update File: foo.txt
@@
-line1
+line1 changed
"""
    p = PatchProposal(changes=patch_text, description="update foo")
    rpa = RealPatchApplier()
    vr = rpa.apply_patch(str(repo_dir), p, dry_run=True)
    assert vr.passed


def test_real_patch_applier_apply(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo2"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    (repo_dir / "foo.txt").write_text("line1\n")
    repo.index.add(["foo.txt"])
    repo.index.commit("init")

    patch_text = """*** Begin Patch
*** Update File: foo.txt
@@
-line1
+line1 changed
"""
    p = PatchProposal(changes=patch_text, description="update foo")
    rpa = RealPatchApplier()
    vr = rpa.apply_patch(str(repo_dir), p, dry_run=False)
    assert vr.passed
    # file should be updated
    content = (repo_dir / "foo.txt").read_text()
    assert "changed" in content
