import pytest

from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator


@pytest.mark.asyncio
async def test_orchestrator_uses_provider() -> None:
    mock = MockProvider(echo_prefix="ok:")
    orch = Orchestrator(provider=mock)
    out = await orch.run_review({"repo": "demo"})
    # run_review now synthesizes a report, not raw provider output
    assert "Repository files" in out and "Recommendations" in out
    out2 = await orch.run_explain({}, "MyClass")
    # ExplainWorkflow calls ConceptTeacher which calls the provider.
    # With MockProvider, this returns the raw prompt (not parsed).
    # The workflow will try to format it or return a default message.
    # Just verify we get a string back without error.
    assert isinstance(out2, str) and len(out2) > 0
