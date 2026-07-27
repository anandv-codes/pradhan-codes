"""Test RefactorWorkflow."""

from unittest.mock import MagicMock

from mentor.application.workflows.base import WorkflowResult
from mentor.application.workflows.refactor_workflow import RefactorWorkflow
from mentor.domain.engineering_task.models import TaskContext


class TestRefactorWorkflow:
    """Test RefactorWorkflow execute method."""

    def test_execute_returns_workflow_result_with_patch_proposals(self, monkeypatch) -> None:
        """RefactorWorkflow.execute returns WorkflowResult with patch_proposals."""
        # Arrange
        mock_provider = MagicMock()
        workflow = RefactorWorkflow(provider=mock_provider)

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
        result = workflow.execute(tc, target="TestTarget")

        # Assert
        assert isinstance(result, WorkflowResult)
        assert result.report is not None
        assert isinstance(result.patch_proposals, list)
        assert len(result.patch_proposals) > 0
