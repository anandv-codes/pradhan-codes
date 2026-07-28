"""Test RefactorWorkflow."""

from unittest.mock import MagicMock

import pytest

from mentor.application.workflows.base import WorkflowResult
from mentor.application.workflows.refactor_workflow import RefactorWorkflow
from mentor.domain.engineering_task.models import TaskContext


def _make_mock_registry():
    """Build a minimal ToolRegistry pre-loaded with repo_scanner for refactor_workflow."""
    from mentor.application.tools.definitions import AGENT_POLICIES, TOOL_DEFINITIONS
    from mentor.application.tools.registry import ToolRegistry

    registry = ToolRegistry()
    registry.register_tools(TOOL_DEFINITIONS)
    for policy in AGENT_POLICIES.values():
        registry.set_agent_policy(policy)
    return registry


class TestRefactorWorkflow:
    """Test RefactorWorkflow execute method."""

    @pytest.mark.asyncio
    async def test_execute_returns_workflow_result_with_patch_proposals(self, monkeypatch) -> None:
        """RefactorWorkflow.execute returns WorkflowResult with patch_proposals."""
        # Arrange
        mock_provider = MagicMock()
        workflow = RefactorWorkflow(provider=mock_provider, tool_registry=_make_mock_registry())

        tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={"path": "."})

        # Mock RefactoringPlanner and RepositoryScanner
        import mentor.application.workflows.refactor_workflow as rwm
        from mentor.domain.recommendation.models import PatchProposal

        mock_repo_knowledge = MagicMock()
        mock_repo_knowledge.file_list = ["test.py"]

        monkeypatch.setattr(rwm.RepositoryScanner, "scan", lambda self: mock_repo_knowledge)

        # Create a real PatchProposal instead of a MagicMock
        mock_patch = PatchProposal(
            changes="code changes",
            description="Mock patch",
            confidence=0.8,
        )

        monkeypatch.setattr(rwm.RefactoringPlanner, "run", lambda self, ctx, target: mock_patch)

        # Act
        result = await workflow.execute(tc, target="TestTarget")

        # Assert
        assert isinstance(result, WorkflowResult)
        assert result.report is not None
        assert isinstance(result.patch_proposals, list)
        assert len(result.patch_proposals) > 0
