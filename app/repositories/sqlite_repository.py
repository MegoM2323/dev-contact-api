"""Опциональный SQLite-репозиторий обращений (включается через USE_SQLITE=true)."""
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.repositories.base import ContactRepository

logger = get_logger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id    TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL,
    phone         TEXT    NOT NULL,
    email         TEXT    NOT NULL,
    comment       TEXT    NOT NULL,
    sentiment     TEXT    NOT NULL,
    category      TEXT    NOT NULL,
    owner_sent    INTEGER NOT NULL DEFAULT 0,
    copy_sent     INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contacts_sentiment ON contacts(sentiment);
CREATE INDEX IF NOT EXISTS idx_contacts_category  ON contacts(category);
CREATE INDEX IF NOT EXISTS idx_contacts_created   ON contacts(created_at);

CREATE TABLE IF NOT EXISTS counters (
    name  TEXT PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);
"""


class SqliteContactRepository(ContactRepository):
    """Хранит заявки в SQLite через параметризованные запросы и транзакции."""

    def __init__(self, db_path: str) -> None:
        self._path = db_path
        self._lock = threading.Lock()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def save(self, record: dict[str, Any]) -> None:
        created = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """INSERT INTO contacts
                   (request_id, name, phone, email, comment, sentiment, category,
                    owner_sent, copy_sent, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record["request_id"],
                    record["name"],
                    record["phone"],
                    record["email"],
                    record["comment"],
                    record.get("sentiment", "unknown"),
                    record.get("category", "unknown"),
                    int(bool(record.get("owner_sent"))),
                    int(bool(record.get("copy_sent"))),
                    created,
                ),
            )
            sent = int(bool(record.get("owner_sent"))) + int(bool(record.get("copy_sent")))
            if sent:
                self._bump(conn, "emails_sent", sent)

    def _bump(self, conn: sqlite3.Connection, name: str, amount: int) -> None:
        conn.execute(
            """INSERT INTO counters (name, value) VALUES (?, ?)
               ON CONFLICT(name) DO UPDATE SET value = value + excluded.value""",
            (name, amount),
        )

    def increment(self, field: str, amount: int = 1) -> None:
        with self._lock, self._connect() as conn:
            self._bump(conn, field, amount)

    def metrics(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) AS c FROM contacts").fetchone()["c"]
            by_sentiment = {
                row["sentiment"]: row["c"]
                for row in conn.execute(
                    "SELECT sentiment, COUNT(*) AS c FROM contacts GROUP BY sentiment"
                )
            }
            by_category = {
                row["category"]: row["c"]
                for row in conn.execute(
                    "SELECT category, COUNT(*) AS c FROM contacts GROUP BY category"
                )
            }
            counters = {
                row["name"]: row["value"] for row in conn.execute("SELECT name, value FROM counters")
            }
            bounds = conn.execute(
                "SELECT MIN(created_at) AS first, MAX(created_at) AS last FROM contacts"
            ).fetchone()

            return {
                "total_requests": total,
                "by_sentiment": by_sentiment,
                "by_category": by_category,
                "emails_sent": counters.get("emails_sent", 0),
                "email_failures": counters.get("email_failures", 0),
                "rate_limited": counters.get("rate_limited", 0),
                "first_request_at": bounds["first"],
                "last_request_at": bounds["last"],
            }
