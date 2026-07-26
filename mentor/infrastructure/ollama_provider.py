
from __future__ import annotations

import json
from typing import Any

import requests

from mentor.application.models.provider import IModelProvider


class OllamaProvider(IModelProvider):
    """A robust Ollama provider that prefers the `ollama` Python package,
    but falls back to the HTTP API if the package is not available.

    The implementation probes for common entry points on the `ollama`
    package to remain forward compatible.
    """

    def __init__(self, host: str = "http://localhost:11434", model: str | None = None) -> None:
        self.host = host.rstrip("/")
        self.model = model
        self._ollama_module = None
        # Try to import the official Python package if installed
        try:
            import ollama as _ollama  # type: ignore

            self._ollama_module = _ollama
        except Exception:
            self._ollama_module = None

    def _http_post(self, path: str, payload: dict) -> Any:
        url = f"{self.host}{path}"
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def generate(self, prompt: str, **kwargs: Any) -> str:
        # Prefer the Python package API if available
        if self._ollama_module is not None:
            # Probe for commonly exposed callables
            mod = self._ollama_module
            # Common entrypoints across versions may vary; try several
            for fn_name in ("generate", "completion", "complete", "run", "create"):
                fn = getattr(mod, fn_name, None)
                if callable(fn):
                    try:
                        # Many clients accept (model=..., prompt=...)
                        res = fn(model=self.model, prompt=prompt, **kwargs)
                        # If the result is a dict or has 'text', try to extract
                        if isinstance(res, dict):
                            for key in ("text", "generated", "result", "output"):
                                if key in res:
                                    return res[key]
                            return json.dumps(res)
                        return str(res)
                    except TypeError:
                        # Signature mismatch: try calling with positional args
                        try:
                            res = fn(prompt)
                            return str(res)
                        except Exception:
                            continue

        # Fallback to HTTP API compatible with Ollama local server
        try:
            payload = {"model": self.model, "prompt": prompt}
            payload.update(kwargs)
            data = self._http_post("/api/generate", payload)
            if isinstance(data, dict):
                for key in ("text", "generated", "result"):
                    if key in data:
                        return data[key]
                return json.dumps(data)
            return str(data)
        except Exception as exc:
            raise RuntimeError(f"OllamaProvider failed to generate: {exc}") from exc

    def health_check(self) -> bool:
        # If python package present, assume local tooling available
        if self._ollama_module is not None:
            return True
        try:
            url = f"{self.host}/api/status"
            resp = requests.get(url, timeout=5)
            return resp.status_code == 200
        except Exception:
            return False

