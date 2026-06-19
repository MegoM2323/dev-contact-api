"""Роутер формы обратной связи: POST /api/contact."""
from fastapi import APIRouter, Depends, Request

from app.core.dependencies import client_ip, get_contact_service, get_rate_limiter
from app.core.exceptions import RateLimitExceeded
from app.core.logging import get_logger
from app.schemas.contact import ContactRequest, ContactResponse, ErrorResponse
from app.services.contact_service import ContactService
from app.services.rate_limiter import RateLimiter

logger = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["contact"])


@router.post(
    "/contact",
    response_model=ContactResponse,
    status_code=201,
    summary="Принять заявку с формы обратной связи",
    responses={
        201: {"description": "Заявка принята и обработана"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации входных данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def submit_contact(
    payload: ContactRequest,
    request: Request,
    service: ContactService = Depends(get_contact_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> ContactResponse:
    """Валидирует заявку, выполняет AI-анализ, отправляет письма и сохраняет статистику.

    Защищено rate limiting по IP. AI и email работают с graceful fallback —
    недоступность внешних сервисов не приводит к ошибке 5xx.
    """
    ip = client_ip(request)
    allowed, retry_after = limiter.check(ip)
    if not allowed:
        get_rate_limiter()  # noop, гарантирует инициализацию
        service._repo.increment("rate_limited")  # noqa: SLF001
        raise RateLimitExceeded(retry_after)

    logger.info("Принят запрос /api/contact", extra={"context": {"ip": ip, "email": str(payload.email)}})
    return service.process(payload)
