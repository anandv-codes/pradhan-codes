from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, loaded from environment variables and/or a
    `.env` file in the current working directory (see `model_config` below).

    Every field can be overridden by an environment variable matching its
    name case-insensitively, e.g. `MODEL_PROVIDER=ollama`.
    """

    # Ollama connection - only used when model_provider="ollama".
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Base URL of a local or remote Ollama server.",
    )
    ollama_model: str = Field(
        default="llama3.2",
        description="Ollama model name to request completions from.",
    )

    # Model provider selects which IModelProvider implementation
    # `mentor.application.models.provider.create_provider` builds:
    #   - "mock" (also accepts aliases "none"/"test"): MockProvider, no network
    #     calls, safe default for local development and tests.
    #   - "ollama": OllamaProvider, talks to `ollama_host`/`ollama_model` above.
    # Any other value raises a clear ValueError from create_provider().
    model_provider: str = Field(
        default="mock",
        description='Which model provider to use: "mock" or "ollama".',
    )

    # Logging
    log_level: str = Field(
        default="INFO",
        description="Python logging level name (e.g. DEBUG, INFO, WARNING).",
    )

    # Database
    db_path: str = Field(
        default="mentor.db",
        description="Path to the SQLite database file used for session and artifact persistence.",
    )

    model_config = SettingsConfigDict(env_file=".env")
