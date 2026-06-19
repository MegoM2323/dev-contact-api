"""Сервисный слой обработки заявки: анализ → письма → сохранение статистики."""
import uuid
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.repositories.base import ContactRepository
from app.schemas.contact import ContactRequest, ContactResponse
from app.services.ai_service import AIService
from app.services.email_service import EmailService

logger = get_logger(__name__)


class ContactService:
    """Координирует обработку одной заявки между AI, email и репозиторием."""

    def __init__(self, ai: AIService, email: EmailService, repo: ContactRepository) -> None:
        self._ai = ai
        self._email = email
        self._repo = repo

    def process(self, payload: ContactRequest) -> ContactResponse:
        request_id = uuid.uuid4().hex
        received_at = datetime.now(timezone.utc)

        analysis = self._ai.analyze(payload.comment)

        record = {
            "request_id": request_id,
            "name": payload.name,
            "phone": payload.phone,
            "email": str(payload.email),
            "comment": payload.comment,
            "sentiment": analysis.sentiment,
            "category": analysis.category,
            "received_at": received_at.isoformat(),
        }

        delivery = self._email.send_notifications(record)
        record["owner_sent"] = delivery.owner_sent
        record["copy_sent"] = delivery.copy_sent

        if not delivery.owner_sent and not delivery.copy_sent and self._email_was_expected():
            self._repo.increment("email_failures")

        self._repo.save(record)

        logger.info(
            "Заявка обработана",
            extra={"context": {
                "request_id": request_id,
                "sentiment": analysis.sentiment,
                "category": analysis.category,
                "ai_source": analysis.source,
                "owner_sent": delivery.owner_sent,
                "copy_sent": delivery.copy_sent,
            }},
        )

        return ContactResponse(
            request_id=request_id,
            received_at=received_at,
            analysis=analysis,
            email=delivery,
        )

    def _email_was_expected(self) -> bool:
        return self._email._s.smtp_enabled  # noqa: SLF001 — внутреннее знание о конфиге допустимо здесь
