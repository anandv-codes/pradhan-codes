from mentor.application.models.provider import MockProvider
from mentor.application.reasoning.architecture_reviewer import ArchitectureReviewer
from mentor.application.reasoning.code_reviewer import CodeReviewer
from mentor.application.reasoning.concept_teacher import ConceptTeacher
from mentor.application.reasoning.refactoring_planner import RefactoringPlanner
from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.recommendation.models import PatchProposal, Recommendation


def test_reasoners_with_mock_provider() -> None:
    mock = MockProvider(echo_prefix="test:")
    ar = ArchitectureReviewer(provider=mock)
    cr = CodeReviewer(provider=mock)
    ct = ConceptTeacher(provider=mock)
    rp = RefactoringPlanner(provider=mock)

    from mentor.domain.engineering_task.models import TaskContext

    tc = TaskContext(cli_args={"cmd": "review"}, config_snapshot={}, workspace_snapshot={})

    out1 = ar.run(tc)
    # architecture returns dict with lists of domain models
    assert isinstance(out1, dict)
    assert "recommendations" in out1 and isinstance(out1["recommendations"][0], Recommendation)

    out2 = cr.run(tc)
    assert isinstance(out2, dict)
    assert "recommendations" in out2 and isinstance(out2["recommendations"][0], Recommendation)

    out3 = ct.run(tc, topic="unit testing")
    assert isinstance(out3, EngineeringInsight)
    # ConceptTeacher should return an EngineeringInsight with explanation field
    assert isinstance(out3.explanation, str) and len(out3.explanation) > 0

    out4 = rp.run(tc, target="module X")
    assert isinstance(out4, PatchProposal)
    assert "module X" in out4.description or "module X" in out4.changes
