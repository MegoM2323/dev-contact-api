"""Системные эндпоинты: GET /api/health и GET /api/metrics."""
from datetime import datetime

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.dependencies import get_repository
from app.repositories.base import ContactRepository
from app.schemas.contact import HealthResponse, MetricsResponse

router = APIRouter(prefix="/api", tags=["system"])


def _parse_dt(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


@router.get("/health", response_model=HealthResponse, summary="Проверка работоспособности сервиса")
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Возвращает статус сервиса и активную конфигурацию интеграций."""
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        ai_provider=settings.ai_provider,
        smtp_enabled=settings.smtp_enabled,
    )


@router.get("/metrics", response_model=MetricsResponse, summary="Статистика обращений")
def metrics(repo: ContactRepository = Depends(get_repository)) -> MetricsResponse:
    """Возвращает агрегированную статистику обращений из хранилища."""
    data = repo.metrics()
    return MetricsResponse(
        total_requests=data["total_requests"],
        by_sentiment=data["by_sentiment"],
        by_category=data["by_category"],
        emails_sent=data["emails_sent"],
        email_failures=data["email_failures"],
        rate_limited=data["rate_limited"],
        first_request_at=_parse_dt(data["first_request_at"]),
        last_request_at=_parse_dt(data["last_request_at"]),
    )
