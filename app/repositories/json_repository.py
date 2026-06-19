"""Файловый (JSON) репозиторий обращений и статистики."""
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.repositories.base import ContactRepository

logger = get_logger(__name__)


def _empty_metrics() -> dict[str, Any]:
    return {
        "total_requests": 0,
        "by_sentiment": {},
        "by_category": {},
        "emails_sent": 0,
        "email_failures": 0,
        "rate_limited": 0,
        "first_request_at": None,
        "last_request_at": None,
    }


class JsonContactRepository(ContactRepository):
    """Хранит агрегированную статистику в JSON-файле, заявки — построчно в JSONL.

    Потокобезопасность обеспечивается единым lock — FastAPI выполняет sync-эндпоинты
    в threadpool, поэтому конкурентный доступ к файлу возможен.
    """

    def __init__(self, metrics_file: str, data_dir: str) -> None:
        self._metrics_path = Path(metrics_file)
        self._records_path = Path(data_dir) / "contacts.jsonl"
        self._lock = threading.Lock()
        self._metrics_path.parent.mkdir(parents=True, exist_ok=True)
        self._records_path.parent.mkdir(parents=True, exist_ok=True)
        if not self._metrics_path.exists():
            self._write_metrics(_empty_metrics())

    def _read_metrics(self) -> dict[str, Any]:
        try:
            with self._metrics_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            base = _empty_metrics()
            base.update(data)
            return base
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            logger.warning("Не удалось прочитать метрики, сброс к пустым", extra={"context": {"error": str(exc)}})
            return _empty_metrics()

    def _write_metrics(self, metrics: dict[str, Any]) -> None:
        tmp = self._metrics_path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(metrics, fh, ensure_ascii=False, indent=2, default=str)
        tmp.replace(self._metrics_path)

    def save(self, record: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            with self._records_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

            metrics = self._read_metrics()
            metrics["total_requests"] += 1

            sentiment = record.get("sentiment", "unknown")
            category = record.get("category", "unknown")
            metrics["by_sentiment"][sentiment] = metrics["by_sentiment"].get(sentiment, 0) + 1
            metrics["by_category"][category] = metrics["by_category"].get(category, 0) + 1

            if record.get("owner_sent"):
                metrics["emails_sent"] += 1
            if record.get("copy_sent"):
                metrics["emails_sent"] += 1

            if metrics["first_request_at"] is None:
                metrics["first_request_at"] = now
            metrics["last_request_at"] = now

            self._write_metrics(metrics)

    def increment(self, field: str, amount: int = 1) -> None:
        with self._lock:
            metrics = self._read_metrics()
            metrics[field] = metrics.get(field, 0) + amount
            self._write_metrics(metrics)

    def metrics(self) -> dict[str, Any]:
        with self._lock:
            return self._read_metrics()
