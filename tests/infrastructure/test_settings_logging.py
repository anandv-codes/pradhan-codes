import structlog
from mentor.infrastructure.logging_setup import init_logging
from mentor.infrastructure.settings import Settings


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://example.local:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    s = Settings()
    assert s.ollama_host == "http://example.local:11434"
    assert s.ollama_model == "test-model"
    assert s.log_level == "DEBUG"


def test_init_logging_runs(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    s = Settings()
    init_logging(s)

    logger = structlog.get_logger()
    # Should be able to bind and log without raising
    logger.info("smoke", ok=True)


def test_workflow_logging_emits_events() -> None:
    """Test that structlog logger can be bound with task_id and trace_id."""
    structlog.reset_defaults()
    structlog.configure(
        processors=[
            structlog.processors.KeyValueRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
    )

    logger = structlog.get_logger()
    # Should be able to bind task_id and trace_id without raising
    bound_logger = logger.bind(task_id="test-id", trace_id="test-trace")
    bound_logger.info("test.event", status="ok")

    # Reset to avoid affecting other tests
    structlog.reset_defaults()
