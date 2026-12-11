"""Central configuration management.

All settings are loaded from environment variables (optionally from a
backend/.env file). No module may hardcode configuration values or secrets;
import `get_settings()` instead.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application identity
    app_name: str = "Driver Safety & Fleet Management System"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    log_level: str = "INFO"

    # Server
    host: str = "127.0.0.1"
    port: int = 8000

    # CORS - comma-separated origins in the environment
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database: SQLite locally; switch to postgresql:// when migrating.
    database_url: str = ""

    # Auth (Phase 3)
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Alcohol screening (Phase 7) - MQ-3 is a PROTOTYPE VAPOUR sensor.
    # These are relative thresholds over a calibrated clean-air baseline in
    # arbitrary ADC units. They are NOT BAC values and imply no legal limit.
    mq3_baseline_raw: float = 102.0
    mq3_threshold_delta: float = 60.0
    mq3_warmup_seconds: int = 60
    mq3_min_samples: int = 5
    mq3_max_sample_spread: float = 45.0

    # GPS / speed monitoring (Phase 8). Overspeed detection REQUIRES an
    # explicit limit: None disables automatic overspeed classification
    # entirely (readings classify as 'no_limit_available', no auto-violation).
    # This default is a project-wide display/analysis aid, not a legal limit.
    default_speed_limit_kmh: float | None = None

    # Camera AI (Phase 9). Detections at/above the confidence threshold are
    # recorded as pending violations; below it they are logged as 'uncertain'
    # and never raise a violation on their own (temporal verification, Phase 10).
    camera_confidence_threshold: float = 0.75
    camera_temporal_window: int = 3
    camera_weights_path: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
