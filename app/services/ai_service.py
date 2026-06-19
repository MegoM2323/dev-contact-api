"""AI-сервис: анализ тональности и классификация обращения с graceful fallback.

Если AI-провайдер не настроен или недоступен — используется локальный лексический
анализатор на правилах. Сервис всегда возвращает результат и никогда не падает.
"""
from __future__ import annotations

import json
import re

from app.core.config import Settings
from app.core.logging import get_logger
from app.prompts import sentiment as prompts
from app.schemas.contact import AIAnalysis

logger = get_logger(__name__)

# --- Лексиконы для локального fallback ---
_NEGATIVE_WORDS = {
    "плохо", "ужасно", "отвратительно", "ошибка", "баг", "не работает", "сломал",
    "разочарован", "жалоба", "проблема", "медленно", "зависает", "крах", "bad",
    "terrible", "awful", "broken", "bug", "error", "crash", "slow", "hate", "worst",
    "disappointed", "useless",
}
_POSITIVE_WORDS = {
    "отлично", "супер", "класс", "спасибо", "благодарю", "круто", "восхитительно",
    "люблю", "нравится", "прекрасно", "великолепно", "good", "great", "awesome",
    "excellent", "love", "thanks", "thank", "amazing", "perfect", "nice", "wonderful",
}

# Ключевые слова для классификации категории (локальный fallback).
_CATEGORY_KEYWORDS = {
    "bug_report": {"баг", "ошибка", "не работает", "сломал", "bug", "error", "crash", "broken", "issue"},
    "collaboration": {"сотрудничество", "проект", "вакансия", "работа", "найм", "hire", "job",
                       "collaborate", "project", "partnership", "freelance"},
    "question": {"вопрос", "как", "почему", "можно ли", "?", "question", "how", "why", "can you"},
    "feedback": {"отзыв", "предложение", "feedback", "suggest", "review", "opinion"},
    "spam": {"casino", "viagra", "crypto pump", "loan", "betting", "ставки", "казино"},
}


class AIService:
    """Инкапсулирует обращение к AI-провайдеру и локальный fallback."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None
        self._provider = settings.ai_provider
        if self._provider == "anthropic" and settings.ai_api_key:
            self._client = self._init_anthropic()
        elif self._provider == "openai" and settings.ai_api_key:
            self._client = self._init_openai()
        elif self._provider != "none":
            logger.warning(
                "AI-провайдер указан, но ключ отсутствует — используется локальный fallback",
                extra={"context": {"provider": self._provider}},
            )

    def _init_anthropic(self):
        try:
            import anthropic

            kwargs = {"api_key": self._settings.ai_api_key, "timeout": self._settings.ai_timeout}
            if self._settings.ai_base_url:
                kwargs["base_url"] = self._settings.ai_base_url
            return anthropic.Anthropic(**kwargs)
        except Exception as exc:  # noqa: BLE001 — инициализация не должна валить сервис
            logger.error("Не удалось инициализировать Anthropic-клиент", extra={"context": {"error": str(exc)}})
            return None

    def _init_openai(self):
        try:
            from openai import OpenAI

            kwargs = {"api_key": self._settings.ai_api_key, "timeout": self._settings.ai_timeout}
            if self._settings.ai_base_url:
                kwargs["base_url"] = self._settings.ai_base_url
            return OpenAI(**kwargs)
        except Exception as exc:  # noqa: BLE001
            logger.error("Не удалось инициализировать OpenAI-клиент", extra={"context": {"error": str(exc)}})
            return None

    def analyze(self, comment: str) -> AIAnalysis:
        """Анализирует комментарий. При любой ошибке AI — корректный fallback."""
        if self._client is not None:
            try:
                if self._provider == "anthropic":
                    return self._analyze_anthropic(comment)
                if self._provider == "openai":
                    return self._analyze_openai(comment)
            except Exception as exc:  # noqa: BLE001 — graceful fallback обязателен по ТЗ
                logger.warning(
                    "Ошибка AI-провайдера, переключаюсь на локальный анализ",
                    extra={"context": {"provider": self._provider, "error": str(exc)}},
                )
        return self._analyze_local(comment)

    def _analyze_anthropic(self, comment: str) -> AIAnalysis:
        message = self._client.messages.create(
            model=self._settings.ai_model,
            max_tokens=self._settings.ai_max_tokens,
            system=prompts.SYSTEM_PROMPT,
            output_config={"format": {"type": "json_schema", "schema": prompts.RESPONSE_SCHEMA}},
            messages=[{"role": "user", "content": prompts.build_user_prompt(comment)}],
        )
        text = "".join(block.text for block in message.content if block.type == "text")
        data = json.loads(text)
        return AIAnalysis(
            sentiment=data["sentiment"],
            category=data["category"],
            confidence=float(data.get("confidence", 0.8)),
            source="ai",
        )

    def _analyze_openai(self, comment: str) -> AIAnalysis:
        completion = self._client.chat.completions.create(
            model=self._settings.ai_model,
            max_tokens=self._settings.ai_max_tokens,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompts.SYSTEM_PROMPT},
                {"role": "user", "content": prompts.build_user_prompt(comment)},
            ],
        )
        data = json.loads(completion.choices[0].message.content)
        return AIAnalysis(
            sentiment=data["sentiment"],
            category=data["category"],
            confidence=float(data.get("confidence", 0.8)),
            source="ai",
        )

    def _analyze_local(self, comment: str) -> AIAnalysis:
        """Локальный лексический анализ на правилах — fallback без внешних вызовов."""
        lowered = comment.lower()
        words = set(re.findall(r"[\w']+", lowered)) | {lowered}

        pos = sum(1 for w in _POSITIVE_WORDS if w in lowered)
        neg = sum(1 for w in _NEGATIVE_WORDS if w in lowered)

        if neg > pos:
            sentiment = "negative"
        elif pos > neg:
            sentiment = "positive"
        else:
            sentiment = "neutral"

        category = "other"
        best_score = 0
        for cat, keywords in _CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in lowered)
            if score > best_score:
                best_score = score
                category = cat

        # Грубая оценка уверенности по силе сигнала.
        signal = abs(pos - neg) + best_score
        confidence = min(0.5 + 0.1 * signal, 0.9)

        return AIAnalysis(
            sentiment=sentiment,
            category=category,
            confidence=round(confidence, 2),
            source="fallback",
        )
