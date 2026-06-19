"""Pydantic-схемы запросов и ответов формы обратной связи."""
import re
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

# Телефон: международный формат, 7-18 цифр, допустимы пробелы/скобки/дефисы и ведущий +.
_PHONE_RE = re.compile(r"^\+?[\d\s().-]{7,20}$")


class ContactRequest(BaseModel):
    """Входящая заявка с формы обратной связи."""

    name: str = Field(..., min_length=2, max_length=100, description="Имя отправителя")
    phone: str = Field(..., min_length=7, max_length=20, description="Контактный телефон")
    email: EmailStr = Field(..., description="Email отправителя")
    comment: str = Field(..., min_length=5, max_length=2000, description="Текст обращения")

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Имя не может быть пустым")
        return v

    @field_validator("phone")
    @classmethod
    def phone_format(cls, v: str) -> str:
        v = v.strip()
        if not _PHONE_RE.match(v):
            raise ValueError("Некорректный формат телефона")
        digits = re.sub(r"\D", "", v)
        if not (7 <= len(digits) <= 18):
            raise ValueError("Телефон должен содержать от 7 до 18 цифр")
        return v

    @field_validator("comment")
    @classmethod
    def comment_not_blank(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Комментарий слишком короткий")
        return v


class AIAnalysis(BaseModel):
    """Результат AI-анализа обращения."""

    sentiment: str = Field(..., description="Тональность: positive | neutral | negative")
    category: str = Field(..., description="Тип обращения")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Уверенность модели [0..1]")
    source: str = Field(..., description="Источник анализа: ai | fallback")


class EmailDelivery(BaseModel):
    """Статус отправки писем."""

    owner_sent: bool = Field(..., description="Письмо владельцу отправлено")
    copy_sent: bool = Field(..., description="Копия пользователю отправлена")
    detail: str = Field(..., description="Пояснение к статусу доставки")


class ContactResponse(BaseModel):
    """Ответ на успешно принятую заявку."""

    status: str = Field(default="accepted", description="Статус обработки заявки")
    request_id: str = Field(..., description="Уникальный идентификатор заявки")
    received_at: datetime = Field(..., description="Время приёма заявки (UTC)")
    analysis: AIAnalysis
    email: EmailDelivery


class HealthResponse(BaseModel):
    status: str
    version: str
    ai_provider: str
    smtp_enabled: bool


class MetricsResponse(BaseModel):
    total_requests: int
    by_sentiment: dict[str, int]
    by_category: dict[str, int]
    emails_sent: int
    email_failures: int
    rate_limited: int
    first_request_at: datetime | None
    last_request_at: datetime | None


class ErrorResponse(BaseModel):
    error: str
    detail: str | list[dict] | None = None
