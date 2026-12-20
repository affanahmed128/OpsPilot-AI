"""Centralized application configuration powered by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve backend/.env regardless of the working directory uvicorn is launched from.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Typed environment settings for the OpsPilot backend.

    Values are loaded from environment variables first, then from backend/.env
    if present. Database credentials are never hardcoded in source code.
    """

    APP_NAME: str = Field(default="OpsPilot", description="Display name of the application.")
    APP_VERSION: str = Field(default="0.1.0", description="Semantic version of the API.")
    DEBUG: bool = Field(default=False, description="Enable debug mode for local development.")
    DATABASE_URL: str = Field(
        default="",
        description="SQLAlchemy connection URL for MySQL (supplied via environment or .env).",
    )

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is parsed once per process."""
    return Settings()


settings = get_settings()
