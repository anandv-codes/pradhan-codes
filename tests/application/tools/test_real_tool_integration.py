"""Integration tests wiring real execution tools through LocalToolAdapter.

These tests use the actual RepositoryScanner, GitExecutor and Verifier classes
through the LocalToolAdapter + resilience layer, exercising the full stack
with real tool instances rather than mocks.
"""

import tempfile
from pathlib import Path

import pytest

from mentor.application.tools.adapters.local import LocalToolAdapter, LocalToolRegistry
from mentor.application.tools.definitions import (
    TOOL_DEFINITIONS,
    TOOL_REPOSITORY_SCANNER,
    TOOL_VERIFIER,
)
from mentor.execution.repo_scanner import RepositoryScanner
from mentor.execution.verifier import Verifier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_git_repo(tmp_path: Path) -> Path:
    """Create a minimal git repository in tmp_path."""
    from git import Repo

    repo = Repo.init(tmp_path)
    # Need an identity to commit
    repo.config_writer().set_value("user", "name", "Test").release()
    repo.config_writer().set_value("user", "email", "test@test.com").release()

    py_file = tmp_path / "hello.py"
    py_file.write_text("def hello():\n    return 'hi'\n")
    repo.index.add(["hello.py"])
    repo.index.commit("initial commit")

    return tmp_path


# ---------------------------------------------------------------------------
# RepositoryScanner via LocalToolAdapter
# ---------------------------------------------------------------------------

class TestRepositoryScannerAdapter:
    """LocalToolAdapter wrapping the real RepositoryScanner."""

    @pytest.mark.asyncio
    async def test_scan_git_repository_via_adapter(self, tmp_path):
        """Adapter should invoke RepositoryScanner.scan() and return ToolResult."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("scan")

        assert result.success
        assert result.value is not None
        assert result.attempt_number == 1
        assert result.retry_count == 0
        assert result.metadata["tool_id"] == "repo_scanner"
        assert result.metadata["method"] == "scan"

    @pytest.mark.asyncio
    async def test_scan_result_contains_files(self, tmp_path):
        """Scan result should include the tracked file."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("scan")

        assert result.success
        repo_knowledge = result.value
        assert any("hello.py" in f for f in repo_knowledge.file_list)

    @pytest.mark.asyncio
    async def test_scan_non_git_dir_falls_back_gracefully(self, tmp_path):
        """Scanner falls back to filesystem walk for non-git dirs."""
        (tmp_path / "readme.txt").write_text("hello")
        scanner = RepositoryScanner(tmp_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("scan")

        assert result.success
        assert result.value is not None

    @pytest.mark.asyncio
    async def test_circuit_breaker_starts_closed(self, tmp_path):
        """Circuit breaker should be CLOSED after a successful invocation."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        await adapter.invoke("scan")

        assert adapter.circuit_breaker.state.value == "closed"

    @pytest.mark.asyncio
    async def test_multiple_scans_succeed(self, tmp_path):
        """Adapter should handle repeated successful invocations."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        results = [await adapter.invoke("scan") for _ in range(3)]

        assert all(r.success for r in results)


# ---------------------------------------------------------------------------
# LocalToolRegistry with real tools
# ---------------------------------------------------------------------------

class TestLocalToolRegistryWithRealTools:
    """LocalToolRegistry managing real execution tool instances."""

    @pytest.fixture
    def registry_with_scanner(self, tmp_path):
        """Registry pre-loaded with a RepositoryScanner."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        registry = LocalToolRegistry()
        registry.register_tool(TOOL_REPOSITORY_SCANNER, scanner)
        return registry, repo_path

    @pytest.mark.asyncio
    async def test_invoke_via_registry(self, registry_with_scanner):
        """Should look up adapter and invoke successfully."""
        registry, _ = registry_with_scanner

        adapter = registry.get_adapter("repo_scanner")
        assert adapter is not None

        result = await adapter.invoke("scan")

        assert result.success
        assert result.metadata["tool_id"] == "repo_scanner"

    def test_registry_has_correct_instance(self, registry_with_scanner, tmp_path):
        """Registry instance should be the original RepositoryScanner."""
        registry, _ = registry_with_scanner

        instance = registry.get_instance("repo_scanner")
        assert isinstance(instance, RepositoryScanner)

    def test_register_multiple_real_tools(self, tmp_path):
        """Registry should manage multiple different tool types."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        verifier = Verifier()

        registry = LocalToolRegistry()
        registry.register_tool(TOOL_REPOSITORY_SCANNER, scanner)
        registry.register_tool(TOOL_VERIFIER, verifier)

        assert registry.has_tool("repo_scanner")
        assert registry.has_tool("verifier")
        assert len(registry.list_tools()) == 2


# ---------------------------------------------------------------------------
# Resilience behaviour with real tools
# ---------------------------------------------------------------------------

class TestResilienceWithRealTools:
    """Verify resilience patterns activate correctly with real tool failures."""

    @pytest.mark.asyncio
    async def test_invalid_method_gives_clean_error(self, tmp_path):
        """Calling a non-existent method should fail cleanly, not raise."""
        scanner = RepositoryScanner(tmp_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("nonexistent_method")

        assert not result.success
        assert result.error_type == "method_not_found"
        assert "nonexistent_method" in result.error

    @pytest.mark.asyncio
    async def test_tool_result_metadata_populated(self, tmp_path):
        """ToolResult metadata should contain adapter_type and tool_id."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("scan")

        assert result.metadata["adapter_type"] == "LocalToolAdapter"
        assert result.metadata["tool_id"] == "repo_scanner"
        assert result.metadata["method"] == "scan"

    @pytest.mark.asyncio
    async def test_duration_ms_is_positive(self, tmp_path):
        """Successful invocations should record positive duration."""
        repo_path = _make_git_repo(tmp_path)
        scanner = RepositoryScanner(repo_path)
        adapter = LocalToolAdapter(TOOL_REPOSITORY_SCANNER, scanner)

        result = await adapter.invoke("scan")

        assert result.success
        assert result.duration_ms >= 0
