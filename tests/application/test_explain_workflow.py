"""Test ExplainWorkflow."""

from unittest.mock import MagicMock

import pytest

from mentor.application.workflows.base import WorkflowResult
from mentor.application.workflows.explain_workflow import ExplainWorkflow
from mentor.domain.engineering_task.models import TaskContext


class TestExplainWorkflow:
    """Test ExplainWorkflow execute method."""

    @pytest.mark.asyncio
    async def test_execute_returns_workflow_result_with_insights(self, monkeypatch) -> None:
        """ExplainWorkflow.execute returns WorkflowResult with insights."""
        # Arrange
        mock_provider = MagicMock()
        workflow = ExplainWorkflow(provider=mock_provider)

        tc = TaskContext(cli_args={}, config_snapshot={}, workspace_snapshot={"path": "."})

        # Mock ConceptTeacher to return a mock insight that passes isinstance check
        import mentor.application.workflows.explain_workflow as ewm
        from mentor.domain.insight.models import EngineeringInsight

        # Create a real EngineeringInsight object instead of a MagicMock
        mock_insight = EngineeringInsight(
            topic="TestSymbol",
            explanation="Mock explanation",
            principles=[],
            examples=[],
            tradeoffs="",
        )

        monkeypatch.setattr(ewm.ConceptTeacher, "run", lambda self, ctx, topic: mock_insight)

        # Act
        result = await workflow.execute(tc, symbol="TestSymbol")

        # Assert
        assert isinstance(result, WorkflowResult)
        assert result.report is not None
        assert isinstance(result.insights, list)
        assert len(result.insights) > 0
