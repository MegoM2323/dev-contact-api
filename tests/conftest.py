"""Общие фикстуры pytest: изолированное окружение и TestClient."""
import importlib
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Создаёт приложение с временным каталогом данных и сброшенными синглтонами.

    Каждый тест получает чистое файловое хранилище, rate-limit и метрики.
    AI=none и SMTP=false по умолчанию — детерминированный fallback без внешних вызовов.
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("LOG_FILE", str(data_dir / "requests.log"))
    monkeypatch.setenv("METRICS_FILE", str(data_dir / "metrics.json"))
    monkeypatch.setenv("RATE_LIMIT_FILE", str(data_dir / "rate_limit.json"))
    monkeypatch.setenv("AI_PROVIDER", "none")
    monkeypatch.setenv("SMTP_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "3")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("USE_SQLITE", "false")

    # Сбрасываем модули, чтобы lru_cache-синглтоны и Settings пересоздались на новом окружении.
    for name in list(sys.modules):
        if name.startswith("app."):
            del sys.modules[name]

    config = importlib.import_module("app.core.config")
    config.get_settings.cache_clear()
    main = importlib.import_module("app.main")

    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def valid_payload() -> dict:
    return {
        "name": "Иван Петров",
        "phone": "+7 (999) 123-45-67",
        "email": "ivan@example.com",
        "comment": "Здравствуйте! Хочу обсудить возможное сотрудничество по проекту.",
    }
