"""Test ReviewWorkflow."""

from unittest.mock import MagicMock

import pytest

from mentor.application.workflows.base import WorkflowResult
from mentor.application.workflows.review_workflow import ReviewWorkflow
from mentor.domain.engineering_task.models import TaskContext


def _make_mock_registry():
    """Build a minimal ToolRegistry pre-loaded with repo_scanner for review_workflow."""
    from mentor.application.tools.definitions import AGENT_POLICIES, TOOL_DEFINITIONS
    from mentor.application.tools.registry import ToolRegistry

    registry = ToolRegistry()
    registry.register_tools(TOOL_DEFINITIONS)
    for policy in AGENT_POLICIES.values():
        registry.set_agent_policy(policy)
    return registry


class TestReviewWorkflow:
    """Test ReviewWorkflow execute method."""

    @pytest.mark.asyncio
    async def test_execute_returns_workflow_result(self, monkeypatch) -> None:
        """ReviewWorkflow.execute returns WorkflowResult with findings/recommendations/insights."""
        # Arrange
        mock_provider = MagicMock()
        workflow = ReviewWorkflow(provider=mock_provider, tool_registry=_make_mock_registry())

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
        result = await workflow.execute(tc)

        # Assert
        assert isinstance(result, WorkflowResult)
        assert result.report is not None
        assert isinstance(result.findings, list)
        assert isinstance(result.recommendations, list)
        assert isinstance(result.insights, list)

        # Regression: ReviewWorkflow previously had a duplicate, unreachable
        # `return WorkflowResult(...)` block at the end of `execute` that
        # omitted `repository_knowledge`. If that dead code were ever
        # reinstated (or execute() returned from the wrong branch), this
        # would fail because repository_knowledge would come back None.
        assert result.repository_knowledge is mock_repo_knowledge

        # Regression: review reasoners must be grounded with the real scanned
        # RepositoryKnowledge before they run, not reason over an empty
        # context. ReviewWorkflow injects it into workspace_snapshot prior to
        # invoking ArchitectureReviewer/CodeReviewer.
        assert "repository_knowledge" in tc.workspace_snapshot
        assert tc.workspace_snapshot["repository_knowledge"] is not None

