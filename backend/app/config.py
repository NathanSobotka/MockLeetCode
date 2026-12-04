"""App settings, read from environment variables or the repo-root .env file."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = f"sqlite:///{(REPO_ROOT / 'data' / 'app.db').as_posix()}"
    content_dir: Path = REPO_ROOT / "content"

    # Sandbox
    sandbox_mode: Literal["docker", "local"] = "docker"
    sandbox_max_concurrent: int = 4
    docker_image_python: str = "mocklc-runner-python:3.12"

    # LLM (Phase 3; more providers in Phase 8). The Settings page can override provider and
    # model; API keys live only here (.env), never in the database or the browser.
    # "fake" = OfflineFakeProvider: canned, schema-shaped answers, no network, no key.
    # Only for end-to-end tests and demos; the e2e runner sets LLM_PROVIDER=fake.
    llm_provider: Literal["anthropic", "openai", "gemini", "openai_compatible", "fake"] = "anthropic"
    llm_model: str | None = None  # None = the provider's default (see app/llm/provider.py PROVIDERS)
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_compatible_api_key: str | None = None
    openai_compatible_base_url: str | None = None  # e.g. https://openrouter.ai/api/v1
    llm_calls_per_minute: int = 20

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
