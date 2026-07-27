from pathlib import Path

from git import Repo
from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.patch_applier import PatchApplier


def test_patch_applier_records_patch(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    repo = Repo.init(repo_dir)
    # create initial file and commit
    (repo_dir / "README.md").write_text("hello\n")
    repo.index.add(["README.md"])
    repo.index.commit("initial")

    pa = PatchApplier()
    p = PatchProposal(
        changes="--- a/README.md\n+++ b/README.md\n@@\n-hello\n+hello patch\n",
        description="update readme",
    )
    vr = pa.apply_patch(str(repo_dir), p)
    assert vr.passed

    # ensure applied_patches file committed exists on repo
    patches_dir = repo_dir / "applied_patches"
    assert patches_dir.exists()
    files = list(patches_dir.glob("*.patch"))
    assert files
