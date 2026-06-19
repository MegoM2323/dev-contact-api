"""Файловый rate limiter по IP со скользящим окном."""
import json
import threading
import time
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Ограничивает число запросов с одного IP в пределах временного окна.

    Состояние хранится в JSON-файле: {ip: [timestamps...]}. Подходит для одного
    инстанса/файлового деплоя без внешних зависимостей (Redis не требуется).
    """

    def __init__(self, state_file: str, max_requests: int, window_seconds: int) -> None:
        self._path = Path(state_file)
        self._max = max_requests
        self._window = window_seconds
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._write({})

    def _read(self) -> dict[str, list[float]]:
        try:
            with self._path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _write(self, data: dict[str, list[float]]) -> None:
        tmp = self._path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh)
        tmp.replace(self._path)

    def check(self, identifier: str) -> tuple[bool, int]:
        """Регистрирует попытку запроса.

        Возвращает (allowed, retry_after_seconds). Если allowed=False — лимит превышен.
        """
        now = time.time()
        cutoff = now - self._window
        with self._lock:
            data = self._read()
            # Чистим устаревшие записи по всем IP, чтобы файл не рос бесконечно.
            timestamps = [t for t in data.get(identifier, []) if t > cutoff]

            if len(timestamps) >= self._max:
                retry_after = int(self._window - (now - timestamps[0])) + 1
                data[identifier] = timestamps
                self._prune(data, cutoff)
                self._write(data)
                return False, max(retry_after, 1)

            timestamps.append(now)
            data[identifier] = timestamps
            self._prune(data, cutoff)
            self._write(data)
            return True, 0

    @staticmethod
    def _prune(data: dict[str, list[float]], cutoff: float) -> None:
        for ip in list(data.keys()):
            data[ip] = [t for t in data[ip] if t > cutoff]
            if not data[ip]:
                del data[ip]
