from mentor.application.models.provider import MockProvider, create_provider
from mentor.infrastructure.settings import Settings


def test_create_mock_provider_by_default() -> None:
    s = Settings()
    p = create_provider(s)
    assert isinstance(p, MockProvider)
    out = p.generate("hello")
    assert "hello" in out


def test_create_provider_explicit_mock() -> None:
    s = Settings(model_provider="mock")
    p = create_provider(s)
    assert isinstance(p, MockProvider)
