"""Тесты валидации заявки (pydantic) и happy-path /api/contact."""
import pytest


def test_valid_contact_accepted(client, valid_payload):
    resp = client.post("/api/contact", json=valid_payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "accepted"
    assert "request_id" in body
    assert body["analysis"]["sentiment"] in {"positive", "neutral", "negative"}
    assert body["analysis"]["category"]
    assert body["analysis"]["source"] == "fallback"  # AI=none → локальный анализ


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", "А"),                    # слишком короткое имя
        ("name", ""),                      # пустое имя
        ("email", "не-email"),             # некорректный email
        ("phone", "123"),                  # слишком короткий телефон
        ("phone", "abcdefghij"),           # буквы вместо цифр
        ("comment", "ок"),                 # слишком короткий комментарий
    ],
)
def test_invalid_fields_rejected(client, valid_payload, field, value):
    payload = dict(valid_payload)
    payload[field] = value
    resp = client.post("/api/contact", json=payload)
    assert resp.status_code == 422
    assert resp.json()["error"] == "Ошибка валидации"


def test_missing_field_rejected(client, valid_payload):
    payload = dict(valid_payload)
    del payload["email"]
    resp = client.post("/api/contact", json=payload)
    assert resp.status_code == 422


def test_extra_long_comment_rejected(client, valid_payload):
    payload = dict(valid_payload)
    payload["comment"] = "x" * 3000
    resp = client.post("/api/contact", json=payload)
    assert resp.status_code == 422
