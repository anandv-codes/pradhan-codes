
from mentor.domain.engineering_task.models import EngineeringTask, TaskContext
from mentor.domain.insight.models import EngineeringInsight
from mentor.domain.mentor_session.models import MentorSession, SessionWorkspace
from mentor.domain.recommendation.models import (
    Finding,
    PatchProposal,
    Recommendation,
    VerificationResult,
)
from mentor.domain.repository.models import RepositoryKnowledge
from mentor.domain.shared.types import Severity


def test_create_domain_models() -> None:
    # Findings
    f = Finding(description="Missing null check", severity=Severity.Warning, confidence=0.8)
    assert f.id is not None

    # Recommendation
    r = Recommendation(title="Add null check", description="Add guard clause", finding_ids=[f.id])
    assert r.finding_ids == [f.id]

    # Patch proposal
    p = PatchProposal(changes="---old\n+++new", description="Add guard", related_id=r.id)
    assert p.related_id == r.id

    # Verification
    v = VerificationResult(passed=True, errors=[], duration=0.12)
    assert v.passed

    # Insight
    i = EngineeringInsight(
        topic="Dependency Injection",
        explanation="...",
        principles=["DI"],
        examples=["example"],
    )
    assert i.topic == "Dependency Injection"

    # RepositoryKnowledge
    rk = RepositoryKnowledge(
        file_list=["src/mentor/presentation/cli.py"],
        symbols={"cli.py": ["ingest"]},
    )
    assert "src/mentor/presentation/cli.py" in rk.file_list

    # TaskContext and EngineeringTask
    TaskContext(cli_args={"cmd": "review"}, config_snapshot={})
    et = EngineeringTask(input_args={"target": "."})
    assert et.input_args["target"] == "."

    # Session and Workspace
    sw = SessionWorkspace(insights=[i.id], recommendations=[r.id], repository_knowledge_ids=[rk.id])
    session = MentorSession(task_ids=[et.id], workspace=sw)
    assert session.workspace.recommendations == [r.id]
