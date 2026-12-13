"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """WeatherGPT runtime settings."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="WeatherGPT")
    app_env: str = Field(default="development")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")

    database_url: str = Field(
        default="sqlite:///./weathergpt_local.db"
    )

    # AI & external API keys (loaded from environment / .env, never hardcoded)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")
    openweather_api_key: str = Field(default="")
    sarvam_api_key: str = Field(default="")

    # Orchestration & thresholds
    cache_ttl_seconds: int = Field(default=600)
    stale_after_seconds: int = Field(default=1800)
    rate_limit_requests: int = Field(default=120)
    rate_limit_window_seconds: int = Field(default=60)
    coastal_threshold_km: float = Field(default=50.0)
    http_timeout_seconds: float = Field(default=8.0)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
