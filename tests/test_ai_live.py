"""Тесты live-ветки AI-сервиса: разбор ответа провайдера и graceful fallback.

Без реальной сети и без реального ключа — клиент Anthropic подменяется фейком.
"""
import importlib
import sys
import types

import pytest


@pytest.fixture
def anthropic_service(monkeypatch):
    """AIService с активной anthropic-веткой; реальный клиент будет подменён в тесте."""
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    for name in list(sys.modules):
        if name.startswith("app."):
            del sys.modules[name]
    config = importlib.import_module("app.core.config")
    config.get_settings.cache_clear()
    ai_mod = importlib.import_module("app.services.ai_service")
    return ai_mod.AIService(config.get_settings())


def _make_client(text=None, exc=None):
    """Фейковый anthropic-клиент: messages.create отдаёт текстовый блок или бросает exc."""

    class _Messages:
        @staticmethod
        def create(**kwargs):
            if exc is not None:
                raise exc
            block = types.SimpleNamespace(type="text", text=text)
            return types.SimpleNamespace(content=[block])

    class _Client:
        messages = _Messages()

    return _Client()


def test_ai_live_success_parses_json(anthropic_service):
    """Валидный JSON от провайдера -> AIAnalysis с source='ai' и распарсенными полями."""
    service = anthropic_service
    service._provider = "anthropic"
    service._client = _make_client(
        text='{"sentiment": "positive", "category": "feedback", "confidence": 0.91}'
    )

    result = service.analyze("Отличная работа, спасибо!")

    assert result.source == "ai"
    assert result.sentiment == "positive"
    assert result.category == "feedback"
    assert result.confidence == 0.91


def test_ai_live_broken_json_falls_back(anthropic_service):
    """Невалидный JSON в ответе -> graceful fallback без исключения."""
    service = anthropic_service
    service._provider = "anthropic"
    service._client = _make_client(text="это не json")

    result = service.analyze("Отличная работа, спасибо!")

    assert result.source == "fallback"
    assert result.sentiment in {"positive", "neutral", "negative"}


def test_ai_live_exception_falls_back(anthropic_service):
    """Сбой вызова провайдера -> fallback, сервис не падает."""
    service = anthropic_service
    service._provider = "anthropic"
    service._client = _make_client(exc=RuntimeError("boom"))

    result = service.analyze("Отличная работа, спасибо!")

    assert result.source == "fallback"
    assert result.sentiment in {"positive", "neutral", "negative"}
