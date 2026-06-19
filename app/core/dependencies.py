"""Dependency injection: единые экземпляры сервисов и репозитория для приложения."""
from functools import lru_cache

from fastapi import Request

from app.core.config import Settings, get_settings
from app.repositories.base import ContactRepository
from app.repositories.json_repository import JsonContactRepository
from app.repositories.sqlite_repository import SqliteContactRepository
from app.services.ai_service import AIService
from app.services.contact_service import ContactService
from app.services.email_service import EmailService
from app.services.rate_limiter import RateLimiter


@lru_cache
def get_repository() -> ContactRepository:
    settings = get_settings()
    if settings.use_sqlite:
        return SqliteContactRepository(settings.sqlite_path)
    return JsonContactRepository(settings.metrics_file, settings.data_dir)


@lru_cache
def get_ai_service() -> AIService:
    return AIService(get_settings())


@lru_cache
def get_email_service() -> EmailService:
    return EmailService(get_settings())


@lru_cache
def get_rate_limiter() -> RateLimiter:
    s = get_settings()
    return RateLimiter(s.rate_limit_file, s.rate_limit_max_requests, s.rate_limit_window_seconds)


@lru_cache
def get_contact_service() -> ContactService:
    return ContactService(get_ai_service(), get_email_service(), get_repository())


def client_ip(request: Request) -> str:
    """Извлекает IP клиента с учётом обратного прокси (X-Forwarded-For)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
