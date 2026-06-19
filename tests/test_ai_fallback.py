"""Тесты AI-сервиса: локальный fallback и graceful degradation при сбое провайдера."""
import importlib
import sys

import pytest


@pytest.fixture
def ai_service(monkeypatch):
    """AIService в режиме AI_PROVIDER=none (чистый локальный анализ)."""
    monkeypatch.setenv("AI_PROVIDER", "none")
    for name in list(sys.modules):
        if name.startswith("app."):
            del sys.modules[name]
    config = importlib.import_module("app.core.config")
    config.get_settings.cache_clear()
    ai_mod = importlib.import_module("app.services.ai_service")
    return ai_mod.AIService(config.get_settings())


def test_fallback_detects_negative(ai_service):
    result = ai_service.analyze("Всё ужасно, ничего не работает, сплошные баги и ошибки")
    assert result.sentiment == "negative"
    assert result.source == "fallback"
    assert result.category == "bug_report"


def test_fallback_detects_positive(ai_service):
    result = ai_service.analyze("Отличная работа, спасибо, всё супер и круто!")
    assert result.sentiment == "positive"
    assert result.source == "fallback"


def test_fallback_neutral_default(ai_service):
    result = ai_service.analyze("Подскажите, как можно связаться с вами по поводу проекта")
    assert result.sentiment == "neutral"
    assert 0.0 <= result.confidence <= 1.0


def test_ai_error_falls_back_gracefully(monkeypatch):
    """Если AI-клиент бросает исключение — сервис не падает, возвращает fallback."""
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    for name in list(sys.modules):
        if name.startswith("app."):
            del sys.modules[name]
    config = importlib.import_module("app.core.config")
    config.get_settings.cache_clear()
    ai_mod = importlib.import_module("app.services.ai_service")

    service = ai_mod.AIService(config.get_settings())

    class _Boom:
        class messages:
            @staticmethod
            def create(*args, **kwargs):
                raise RuntimeError("AI недоступен")

    service._client = _Boom()  # подменяем клиент на падающий

    result = service.analyze("Любой комментарий для проверки fallback")
    assert result.source == "fallback"
    assert result.sentiment in {"positive", "neutral", "negative"}
