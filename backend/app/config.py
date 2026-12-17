"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for DeadlineMate AI backend."""

    app_name: str = Field(default="DeadlineMate AI")
    app_version: str = Field(default="0.1.0")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    database_path: str = Field(default="./data/deadlinemate.db")
    default_timezone: str = Field(default="Asia/Kolkata")
    cors_origins: str = Field(default="*")

    # AI Extraction Settings (Phase 2)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")
    high_confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    medium_confidence_threshold: float = Field(default=0.55, ge=0.0, le=1.0)

    # Google OAuth Settings (Phase 4 & 5)
    google_oauth_client_id: str = Field(default="")
    google_oauth_client_secret: str = Field(default="")
    google_oauth_redirect_uri: str = Field(
        default="http://localhost:8000/api/v1/auth/google/callback"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_database_path(self) -> Path:
        return Path(self.database_path).expanduser()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
