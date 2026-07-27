"""Test ReviewWorkflow."""

from unittest.mock import MagicMock

from mentor.application.workflows.base import WorkflowResult
from mentor.application.workflows.review_workflow import ReviewWorkflow
from mentor.domain.engineering_task.models import TaskContext


class TestReviewWorkflow:
    """Test ReviewWorkflow execute method."""

    def test_execute_returns_workflow_result(self, monkeypatch) -> None:
        """ReviewWorkflow.execute returns WorkflowResult with findings/recommendations/insights."""
        # Arrange
        mock_provider = MagicMock()
        workflow = ReviewWorkflow(provider=mock_provider)

        tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={"path": "."})

        # Mock the reasoners and scanner used by ReviewWorkflow
        import mentor.application.workflows.review_workflow as rwm

        # Mock RepositoryScanner to return a minimal RepositoryKnowledge
        mock_repo_knowledge = MagicMock()
        mock_repo_knowledge.file_list = ["test.py"]
        mock_repo_knowledge.symbols = {}

        monkeypatch.setattr(rwm.RepositoryScanner, "scan", lambda self: mock_repo_knowledge)

        # Mock reasoners to return predictable outputs
        monkeypatch.setattr(rwm.ArchitectureReviewer, "run", lambda self, ctx: {})
        monkeypatch.setattr(rwm.CodeReviewer, "run", lambda self, ctx: {})
        monkeypatch.setattr(
            rwm.ConceptTeacher, "run", lambda self, ctx, topic: MagicMock(topic=topic)
        )
        monkeypatch.setattr(
            rwm.KnowledgeSynthesizer,
            "synthesize",
            lambda self, **kwargs: {
                "findings": [],
                "recommendations": [],
                "insights": [],
            },
        )

        # Act
        result = workflow.execute(tc)

        # Assert
        assert isinstance(result, WorkflowResult)
        assert result.report is not None
        assert isinstance(result.findings, list)
        assert isinstance(result.recommendations, list)
        assert isinstance(result.insights, list)
