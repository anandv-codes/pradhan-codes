from __future__ import annotations

import re
from pathlib import Path

from git import InvalidGitRepositoryError, Repo

from mentor.domain.repository.models import RepositoryKnowledge


class RepositoryScanner:
    """Scans a repository for files and extracts simple symbol index.

    - Uses GitPython to list tracked files and untracked files (which excludes
      files ignored by .gitignore).
    - For Python files, extracts top-level `def` and `class` names using regex
      as a lightweight symbol index for the MVP.
    """

    PY_SYMBOL_RE = re.compile(r"^\s*(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)

    def __init__(self, repo_path: str | Path) -> None:
        self.repo_path = Path(repo_path).resolve()

    def scan(self) -> RepositoryKnowledge:
        file_list: list[str] = []
        symbols: dict[str, list[str]] = {}
        git_metadata: dict[str, str] = {}

        # Try to open as git repo; if not, fallback to filesystem walk
        try:
            repo = Repo(self.repo_path)
            # tracked files
            tracked = repo.git.ls_files().splitlines()
            # untracked files (gitpython returns untracked excluding ignored)
            untracked = list(repo.untracked_files)
            files = tracked + untracked

            # git metadata
            try:
                git_metadata["branch"] = repo.active_branch.name
            except Exception:
                git_metadata["branch"] = repo.head.commit.hexsha if repo.head.is_valid() else ""

            git_metadata["top_commit"] = repo.head.commit.hexsha if repo.head.is_valid() else ""
        except InvalidGitRepositoryError:
            # fallback: include all files under repo_path
            files = [
                str(p.relative_to(self.repo_path))
                for p in sorted(self.repo_path.rglob("*"), key=lambda item: str(item).lower())
                if p.is_file()
            ]

        # normalize and dedupe
        seen = set()
        for f in sorted(files, key=lambda item: item.lower()):
            if not f:
                continue
            p = Path(f)
            # Normalize to forward slashes so paths are consistent across platforms
            rel = p.as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            file_list.append(rel)

            full_path = (self.repo_path / rel).resolve()
            if full_path.exists() and full_path.suffix == ".py":
                # Try tree-sitter first for more accurate symbol extraction; fall
                # back to a regex-based heuristic if tree-sitter isn't available.
                try:
                    matches = self._extract_symbols_with_treesitter(full_path)
                except Exception:
                    matches = []

                if not matches:
                    try:
                        text = full_path.read_text(encoding="utf8")
                    except Exception:
                        continue
                    matches = self.PY_SYMBOL_RE.findall(text)

                if matches:
                    symbols[rel] = matches

        return RepositoryKnowledge(file_list=file_list, symbols=symbols, git_metadata=git_metadata)

    def _extract_symbols_with_treesitter(self, file_path: Path) -> list[str]:
        """Attempt to extract top-level class and function names using tree-sitter.

        This is optional — if tree-sitter or the language bindings are not
        available, the method raises and the caller will fall back to a
        regex-based extractor.
        """
        try:
            # Import locally to keep runtime optional
            from tree_sitter import Parser

            # `tree_sitter_languages` provides prebuilt language bundles when
            # available; prefer it for simplicity.
            from tree_sitter_languages import get_language

            lang = get_language("python")

            parser = Parser()
            # type: ignore[call-arg]
            parser.set_language(lang)  # type: ignore[attr-defined]

            raw = file_path.read_bytes()
            tree = parser.parse(raw)
            root = tree.root_node

            names: list[str] = []
            stack = [root]
            while stack:
                node = stack.pop()
                if node.type in ("function_definition", "class_definition"):
                    # tree-sitter-python names the identifier field 'name'
                    name_node = node.child_by_field_name("name") or node.child_by_field_name(
                        "identifier"
                    )
                    if name_node is not None:
                        name = raw[name_node.start_byte : name_node.end_byte].decode(
                            "utf-8", errors="ignore"
                        )
                        names.append(name)
                # push children for traversal
                for c in node.children:
                    stack.append(c)

            return names
        except Exception:
            raise
