from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator


def test_orchestrator_uses_provider() -> None:
    mock = MockProvider(echo_prefix="ok:")
    orch = Orchestrator(provider=mock)
    out = orch.run_review({"repo": "demo"})
    # run_review now synthesizes a report, not raw provider output
    assert "Repository files" in out and "Recommendations" in out
    out2 = orch.run_explain({}, "MyClass")
    assert out2.startswith("ok:")
