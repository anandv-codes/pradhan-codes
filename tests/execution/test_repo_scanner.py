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

    assert "src/example.py" in rk.file_list or "src\\example.py" in rk.file_list
    # symbol names should include MyClass and my_function
    found = False
    for syms in rk.symbols.values():
        if "MyClass" in syms and "my_function" in syms:
            found = True
    assert found
