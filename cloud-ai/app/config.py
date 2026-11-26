from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = ""
    app_env: str = "development"
    enable_legacy_endpoint: bool | None = None
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    # Bounded retry policy for transient Gemini API errors (Phase 2.2)
    gemini_retry_max_attempts: int = Field(default=4, ge=1, le=10)
    gemini_retry_initial_delay_seconds: float = Field(default=1.0, ge=0.0, le=30.0)
    gemini_retry_max_delay_seconds: float = Field(default=8.0, ge=0.0, le=60.0)
    gemini_retry_backoff_factor: float = Field(default=2.0, ge=1.0, le=5.0)
    gemini_retry_jitter_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    gemini_retry_max_total_duration_seconds: float = Field(default=20.0, ge=0.0, le=120.0)
    # Benchmark and live integration pacing. Six RPM means at least ten seconds apart.
    gemini_benchmark_requests_per_minute: int = Field(default=6, ge=1, le=6)
    gemini_request_timeout_ms: int | None = Field(default=None, ge=1000, le=120000)

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip() and self.gemini_model.strip())

    @property
    def legacy_endpoint_enabled(self) -> bool:
        """Enable /api/v1/extract/legacy only in explicit non-production dev/test mode."""
        env = self.app_env.strip().lower()
        if env == "production":
            return False
        if self.enable_legacy_endpoint is not None:
            return self.enable_legacy_endpoint
        return env in {"development", "dev", "local", "test", "testing"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
