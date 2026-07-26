from unittest.mock import Mock, patch

from mentor.infrastructure.ollama_provider import OllamaProvider


def test_ollama_provider_http_generate_fallback() -> None:
    provider = OllamaProvider(host="http://localhost:11434", model="test-model")
    # Force HTTP fallback even if `ollama` package is installed in the test env
    provider._ollama_module = None

    mock_resp = Mock()
    mock_resp.raise_for_status = Mock()
    mock_resp.json.return_value = {"text": "generated-by-http"}

    with patch("mentor.infrastructure.ollama_provider.requests.post", return_value=mock_resp) as p:
        out = provider.generate("hello")
        assert out == "generated-by-http"
        p.assert_called_once()


def test_ollama_provider_http_health_check() -> None:
    provider = OllamaProvider(host="http://localhost:11434", model="test-model")
    # Force HTTP fallback even if `ollama` package is installed in the test env
    provider._ollama_module = None

    mock_get = Mock()
    mock_get.status_code = 200

    with patch("mentor.infrastructure.ollama_provider.requests.get", return_value=mock_get) as g:
        ok = provider.health_check()
        assert ok is True
        g.assert_called_once()
