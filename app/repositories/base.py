"""Абстрактный слой репозитория обращений."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any


class ContactRepository(ABC):
    """Контракт хранилища заявок и агрегированной статистики."""

    @abstractmethod
    def save(self, record: dict[str, Any]) -> None:
        """Сохраняет одну обработанную заявку."""

    @abstractmethod
    def metrics(self) -> dict[str, Any]:
        """Возвращает агрегированную статистику обращений."""

    @abstractmethod
    def increment(self, field: str, amount: int = 1) -> None:
        """Инкрементирует служебный счётчик (например, email_failures, rate_limited)."""
