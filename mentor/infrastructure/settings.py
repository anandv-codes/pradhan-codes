from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Ollama connection
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # Model provider: 'mock' | 'ollama'
    model_provider: str = "mock"

    # Logging
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env")
