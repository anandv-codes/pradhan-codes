"""Tests for AgentContextPolicy and filtered context handover."""

from mentor.application.context.models import ContextBundle, ContextType
from mentor.application.context.policies import (
    AGENT_CONTEXT_POLICIES,
    AgentContextPolicy,
    filter_context_bundle,
)
from mentor.domain.recommendation.models import Finding, PatchProposal, Recommendation
from mentor.domain.repository.models import RepositoryKnowledge


class TestAgentContextPolicy:
    """Test AgentContextPolicy.can_access."""

    def test_can_access_allowed_type(self):
        policy = AgentContextPolicy(
            agent_id="test_agent",
            allowed_context_types=[ContextType.REPOSITORY_KNOWLEDGE],
        )

        assert policy.can_access(ContextType.REPOSITORY_KNOWLEDGE) is True

    def test_cannot_access_disallowed_type(self):
        policy = AgentContextPolicy(
            agent_id="test_agent",
            allowed_context_types=[ContextType.REPOSITORY_KNOWLEDGE],
        )

        assert policy.can_access(ContextType.FINDINGS) is False

    def test_empty_allow_list_denies_everything(self):
        policy = AgentContextPolicy(agent_id="test_agent", allowed_context_types=[])

        for context_type in ContextType:
            assert policy.can_access(context_type) is False


class TestFilterContextBundle:
    """Test filter_context_bundle strips disallowed fields."""

    def _full_bundle(self) -> ContextBundle:
        return ContextBundle(
            repository_knowledge=RepositoryKnowledge(file_list=["a.py"]),
            findings=[Finding(description="issue")],
            recommendations=[Recommendation(title="t", description="d")],
            insights=[],
            patch_proposals=[PatchProposal(changes="diff", description="desc")],
        )

    def test_filters_out_disallowed_fields(self):
        policy = AgentContextPolicy(
            agent_id="test_agent",
            allowed_context_types=[ContextType.REPOSITORY_KNOWLEDGE],
        )
        full = self._full_bundle()

        filtered = filter_context_bundle(policy, full)

        assert filtered.repository_knowledge is not None
        assert filtered.findings == []
        assert filtered.recommendations == []
        assert filtered.patch_proposals == []

    def test_keeps_allowed_fields(self):
        policy = AgentContextPolicy(
            agent_id="test_agent",
            allowed_context_types=[ContextType.FINDINGS, ContextType.RECOMMENDATIONS],
        )
        full = self._full_bundle()

        filtered = filter_context_bundle(policy, full)

        assert filtered.repository_knowledge is None
        assert len(filtered.findings) == 1
        assert len(filtered.recommendations) == 1
        assert filtered.patch_proposals == []

    def test_empty_policy_returns_fully_empty_bundle(self):
        policy = AgentContextPolicy(agent_id="test_agent", allowed_context_types=[])
        full = self._full_bundle()

        filtered = filter_context_bundle(policy, full)

        assert filtered.repository_knowledge is None
        assert filtered.findings == []
        assert filtered.recommendations == []
        assert filtered.insights == []
        assert filtered.patch_proposals == []


class TestDefaultAgentContextPolicies:
    """Spot-check the predefined AGENT_CONTEXT_POLICIES defaults."""

    def test_review_workflow_sees_only_repository_knowledge(self):
        policy = AGENT_CONTEXT_POLICIES["review_workflow"]

        assert policy.can_access(ContextType.REPOSITORY_KNOWLEDGE) is True
        assert policy.can_access(ContextType.FINDINGS) is False

    def test_refactor_workflow_sees_findings_and_recommendations(self):
        policy = AGENT_CONTEXT_POLICIES["refactor_workflow"]

        assert policy.can_access(ContextType.REPOSITORY_KNOWLEDGE) is True
        assert policy.can_access(ContextType.FINDINGS) is True
        assert policy.can_access(ContextType.RECOMMENDATIONS) is True
        assert policy.can_access(ContextType.INSIGHTS) is False

    def test_undo_agent_sees_nothing(self):
        policy = AGENT_CONTEXT_POLICIES["undo_agent"]

        for context_type in ContextType:
            assert policy.can_access(context_type) is False

    def test_all_known_agent_ids_present(self):
        expected = {
            "review_workflow",
            "refactor_workflow",
            "explain_workflow",
            "apply_agent",
            "undo_agent",
            "verify_agent",
        }

        assert expected.issubset(AGENT_CONTEXT_POLICIES.keys())
