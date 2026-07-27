from pathlib import Path

from git import Repo
from mentor.execution.repo_scanner import RepositoryScanner


def setup_demo_repo(tmp_path: Path) -> Path:
    repo_dir = tmp_path / "demo"
    repo_dir.mkdir()
    (repo_dir / "src").mkdir()
    f = repo_dir / "src" / "example.py"
    f.write_text(
        """
class MyClass:
    pass

def my_function():
    return 1
""",
        encoding="utf8",
    )

    repo = Repo.init(repo_dir)
    repo.index.add([str(f.relative_to(repo_dir))])
    repo.index.commit("initial commit")
    return repo_dir


def test_repo_scanner_finds_files_and_symbols(tmp_path: Path) -> None:
    repo_dir = setup_demo_repo(tmp_path)
    scanner = RepositoryScanner(repo_dir)
    rk = scanner.scan()

    assert "src/example.py" in rk.file_list
    # symbol names should include MyClass and my_function
    found = False
    for syms in rk.symbols.values():
        if "MyClass" in syms and "my_function" in syms:
            found = True
    assert found


def test_repo_scanner_normalizes_nested_paths(tmp_path: Path) -> None:
    repo_dir = tmp_path / "nested_repo"
    repo_dir.mkdir()
    nested = repo_dir / "src" / "pkg"
    nested.mkdir(parents=True)
    module = nested / "module.py"
    module.write_text("class Example:\n    pass\n", encoding="utf8")

    repo = Repo.init(repo_dir)
    repo.index.add([str(module.relative_to(repo_dir))])
    repo.index.commit("initial commit")

    scanner = RepositoryScanner(repo_dir)
    rk = scanner.scan()

    assert rk.file_list == ["src/pkg/module.py"]
    assert rk.symbols["src/pkg/module.py"] == ["Example"]


def test_repo_scanner_handles_empty_repo(tmp_path: Path) -> None:
    repo_dir = tmp_path / "empty_repo"
    repo_dir.mkdir()
    Repo.init(repo_dir)

    scanner = RepositoryScanner(repo_dir)
    rk = scanner.scan()

    assert rk.file_list == []
    assert rk.symbols == {}
    # An unborn HEAD still resolves to a branch name (e.g. "master"/"main")
    # since it depends only on the symbolic ref, not on any commit existing.
    # Only the commit hash is unavailable before the first commit.
    assert rk.git_metadata["branch"] != ""
    assert rk.git_metadata["top_commit"] == ""


def test_repo_scanner_sorts_non_git_results(tmp_path: Path, monkeypatch) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    alpha = repo_dir / "alpha.py"
    zeta = repo_dir / "zeta.py"
    alpha.write_text("x = 1\n", encoding="utf8")
    zeta.write_text("x = 2\n", encoding="utf8")

    def unsorted_rglob(self, pattern: str):
        return [zeta, alpha]

    monkeypatch.setattr(Path, "rglob", unsorted_rglob)

    scanner = RepositoryScanner(repo_dir)
    rk = scanner.scan()

    assert rk.file_list == ["alpha.py", "zeta.py"]
