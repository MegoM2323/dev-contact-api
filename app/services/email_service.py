"""Email-сервис: отправка письма владельцу и копии пользователю через SMTP.

При недоступности SMTP сервис не падает — ошибка логируется, возвращается
структурированный статус доставки, а эндпоинт отвечает корректным HTTP-кодом.
"""
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.contact import EmailDelivery
from app.templates import emails

logger = get_logger(__name__)


class EmailService:
    """Отправляет HTML-письма через SMTP с graceful degradation."""

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def send_notifications(self, record: dict) -> EmailDelivery:
        """Отправляет письмо владельцу и копию пользователю.

        Возвращает EmailDelivery со статусом каждой отправки. Никогда не бросает
        исключений наружу — все ошибки SMTP перехватываются и логируются.
        """
        if not self._s.smtp_enabled:
            logger.info("SMTP отключён, письма не отправляются", extra={"context": {"request_id": record["request_id"]}})
            return EmailDelivery(owner_sent=False, copy_sent=False, detail="SMTP отключён (SMTP_ENABLED=false)")

        owner_html = emails.render_owner_email(**record)
        copy_html = emails.render_copy_email(**record)

        try:
            with self._smtp() as server:
                owner_sent = self._deliver(
                    server, self._s.owner_email,
                    f"Новое обращение: {record['name']}", owner_html,
                )
                copy_sent = self._deliver(
                    server, record["email"],
                    "Спасибо за ваше обращение", copy_html,
                )
            detail = "Письма отправлены" if owner_sent and copy_sent else "Часть писем не доставлена"
            return EmailDelivery(owner_sent=owner_sent, copy_sent=copy_sent, detail=detail)
        except Exception as exc:  # noqa: BLE001 — SMTP-сбой не должен ронять запрос
            logger.error(
                "Не удалось подключиться к SMTP-серверу",
                extra={"context": {"request_id": record["request_id"], "error": str(exc)}},
            )
            return EmailDelivery(owner_sent=False, copy_sent=False, detail=f"Ошибка SMTP: {exc}")

    def _smtp(self) -> smtplib.SMTP:
        server = smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=self._s.smtp_timeout)
        if self._s.smtp_use_tls:
            server.starttls(context=ssl.create_default_context())
        if self._s.smtp_user:
            server.login(self._s.smtp_user, self._s.smtp_password)
        return server

    def _deliver(self, server: smtplib.SMTP, to_addr: str, subject: str, html: str) -> bool:
        try:
            msg = EmailMessage()
            msg["From"] = self._s.smtp_from
            msg["To"] = to_addr
            msg["Subject"] = subject
            msg.set_content("Для просмотра письма используйте HTML-совместимый клиент.")
            msg.add_alternative(html, subtype="html")
            server.send_message(msg)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Не удалось отправить письмо",
                extra={"context": {"to": to_addr, "error": str(exc)}},
            )
            return False
