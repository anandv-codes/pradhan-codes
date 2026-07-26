from mentor.application.models.provider import MockProvider
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.domain.repository.models import RepositoryKnowledge


def test_orchestrator_review_workflow(monkeypatch):
    # Mock RepositoryScanner.scan to return a small sample
    class MockScanner:
        def __init__(self, path):
            pass

        def scan(self):
            return RepositoryKnowledge(
                file_list=["src/a.py"], symbols={"src/a.py": ["Foo"]}, git_metadata={}
            )

    # Patch the scanner used in orchestrator
    import mentor.application.orchestrator.orchestrator as orch_mod

    monkeypatch.setattr(orch_mod, "RepositoryScanner", MockScanner)

    provider = MockProvider(echo_prefix="ok:")
    orch = Orchestrator(provider=provider)

    report = orch.run_review(None)
    assert "Repository files" in report
    assert "Findings" in report
    assert "Recommendations" in report
