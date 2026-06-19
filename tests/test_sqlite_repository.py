"""Тесты опционального SQLite-репозитория."""
from app.repositories.sqlite_repository import SqliteContactRepository


def _record(rid: str, sentiment: str, category: str) -> dict:
    return {
        "request_id": rid,
        "name": "Тест",
        "phone": "+79990000000",
        "email": "t@example.com",
        "comment": "комментарий",
        "sentiment": sentiment,
        "category": category,
        "owner_sent": True,
        "copy_sent": True,
    }


def test_sqlite_save_and_metrics(tmp_path):
    repo = SqliteContactRepository(str(tmp_path / "contacts.db"))
    repo.save(_record("a1", "positive", "feedback"))
    repo.save(_record("a2", "negative", "bug_report"))

    m = repo.metrics()
    assert m["total_requests"] == 2
    assert m["by_sentiment"]["positive"] == 1
    assert m["by_sentiment"]["negative"] == 1
    assert m["by_category"]["bug_report"] == 1
    assert m["emails_sent"] == 4  # по 2 письма на заявку


def test_sqlite_counters(tmp_path):
    repo = SqliteContactRepository(str(tmp_path / "contacts.db"))
    repo.increment("rate_limited")
    repo.increment("rate_limited", 2)
    repo.increment("email_failures")

    m = repo.metrics()
    assert m["rate_limited"] == 3
    assert m["email_failures"] == 1
