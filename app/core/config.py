"""Конфигурация приложения. Все значения читаются из переменных окружения (.env)."""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Общие ---
    app_name: str = "Dev Contact API"
    app_version: str = "1.0.0"
    environment: Literal["development", "production", "testing"] = "development"
    debug: bool = False

    # --- CORS ---
    # Список разрешённых origin через запятую. По умолчанию ничего не разрешаем (fail-closed для prod).
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # --- Хранилище (файловое) ---
    data_dir: str = "data"
    log_file: str = "data/requests.log"
    metrics_file: str = "data/metrics.json"
    rate_limit_file: str = "data/rate_limit.json"

    # --- Опциональный SQLite репозиторий ---
    use_sqlite: bool = False
    sqlite_path: str = "data/contacts.db"

    # --- Rate limiting (по IP, скользящее окно) ---
    rate_limit_max_requests: int = Field(default=5, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)

    # --- SMTP / Email ---
    smtp_enabled: bool = False
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_from: str = "noreply@example.com"
    owner_email: str = "owner@example.com"
    smtp_timeout: int = 10

    # --- AI ---
    # Провайдер: anthropic | openai | none. При недоступности — локальный fallback.
    ai_provider: Literal["anthropic", "openai", "none"] = "none"
    ai_api_key: str = ""
    ai_model: str = "claude-haiku-4-5"
    ai_base_url: str = ""
    ai_timeout: int = 15
    ai_max_tokens: int = 512

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
