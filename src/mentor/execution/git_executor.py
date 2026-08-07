from __future__ import annotations

from pathlib import Path

from git import GitCommandError, Repo


class GitExecutor:
    def create_branch(self, repo_path: str, branch: str) -> None:
        repo = Repo(repo_path)
        try:
            repo.git.checkout("-b", branch)
        except GitCommandError:
            # branch may already exist; try checkout existing
            repo.git.checkout(branch)

    def commit_file(self, repo_path: str, file_path: str, content: str, message: str) -> None:
        repo = Repo(repo_path)
        abs_path = Path(repo_path) / file_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_text(content, encoding="utf-8")
        repo.index.add([str(abs_path.relative_to(repo_path))])
        repo.index.commit(message)

    def commit_all(self, repo_path: str, message: str) -> str:
        repo = Repo(repo_path)
        repo.git.add("-A")
        repo.index.commit(message)
        return repo.head.commit.hexsha

    def revert_last_commit(self, repo_path: str, hard: bool = True) -> None:
        repo = Repo(repo_path)
        if hard:
            repo.git.reset("--hard", "HEAD~1")
        else:
            repo.git.reset("--soft", "HEAD~1")

    def is_working_tree_clean(self, repo_path: str) -> bool:
        """Return True if the repository has no uncommitted or untracked changes."""
        repo = Repo(repo_path)
        return not repo.is_dirty(untracked_files=True)

    def current_branch(self, repo_path: str) -> str:
        """Return the name of the currently checked-out branch."""
        repo = Repo(repo_path)
        return repo.active_branch.name
