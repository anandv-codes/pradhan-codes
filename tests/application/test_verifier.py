from pathlib import Path

from mentor.execution.verifier import Verifier


def test_verifier_runs_pytest(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    # create a passing pytest test
    tests_dir = repo / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_sample.py").write_text("def test_ok():\n    assert 1 == 1\n")

    v = Verifier()
    vr = v.verify(str(repo))
    assert vr.passed is True
    assert isinstance(vr.duration, float)
