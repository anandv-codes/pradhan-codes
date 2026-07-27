from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from mentor.infrastructure.settings import Settings


class IModelProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, **kwargs: Any) -> str:
        """Generate text for the given prompt."""

    @abstractmethod
    def health_check(self) -> bool:
        """Return True if the provider is healthy/available."""


class MockProvider(IModelProvider):
    def __init__(self, echo_prefix: str = "mocked:") -> None:
        self.echo_prefix = echo_prefix

    def generate(self, prompt: str, **kwargs: Any) -> str:
        # If the prompt requests a JSON-only response, return a simple structured JSON string
        try:
            if "Respond with only JSON" in prompt or "RETURN_JSON" in prompt:
                import json

                # Provide a generic structured response that tests can assert against
                resp = {
                    "summary": f"{self.echo_prefix} summary - {prompt}",
                    "details": prompt,
                    "recommendations": ["keep it simple", "add tests"],
                    "plan": [f"step 1: {prompt}", "step 2"],
                    "explanation": f"{self.echo_prefix} explanation - {prompt}",
                }
                return json.dumps(resp)
        except Exception:
            pass

        return f"{self.echo_prefix} {prompt}"

    def health_check(self) -> bool:
        return True


def create_provider(settings: Settings) -> IModelProvider:
    """Factory to create an IModelProvider from Settings.

    Supported values for `settings.model_provider`:
    - 'mock' : returns a `MockProvider`
    - 'ollama': attempts to return an `OllamaProvider` from infrastructure
    """
    mp = (settings.model_provider or "").lower()
    if mp in ("mock", "none", "test"):
        return MockProvider()

    if mp == "ollama":
        try:
            from mentor.infrastructure.ollama_provider import OllamaProvider

            return OllamaProvider(host=settings.ollama_host, model=settings.ollama_model)
        except Exception as exc:  # pragma: no cover - environment dependent
            raise RuntimeError(f"Failed to create OllamaProvider: {exc}") from exc

    raise ValueError(
        f"Unknown model_provider: {settings.model_provider!r}. "
        'Set MODEL_PROVIDER to "mock" or "ollama".'
    )
