from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "HostMonitor"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql://postgres:postgres@localhost:5432/hostmonitor"
    db_pool_min: int = 2
    db_pool_max: int = 10

    jwt_secret: str = Field(default="change-me-please-use-long-random-string", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    healthcheck_enabled: bool = True
    healthcheck_tick_seconds: int = 10
    healthcheck_default_interval: int = 60
    healthcheck_default_timeout: int = 3
    healthcheck_concurrency: int = 50
    healthcheck_retention_days: int = 30

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "hostmonitor@example.local"
    smtp_tls: bool = True
    email_log_file: str = "logs/emails.log"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_dist: str = "frontend/dist"
    login_max_failures: int = 5
    login_lock_seconds: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def frontend_dist_path(self) -> Path:
        path = Path(self.frontend_dist)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host)


@lru_cache
def get_settings() -> Settings:
    return Settings()
