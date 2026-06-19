"""Тесты системных эндпоинтов: /api/health и /api/metrics."""


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ai_provider"] == "none"
    assert body["smtp_enabled"] is False
    assert "version" in body


def test_metrics_empty(client):
    resp = client.get("/api/metrics")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_requests"] == 0
    assert body["by_sentiment"] == {}
    assert body["first_request_at"] is None


def test_metrics_after_requests(client, valid_payload):
    client.post("/api/contact", json=valid_payload)
    client.post("/api/contact", json={**valid_payload, "comment": "Ужасный баг, ничего не работает!"})

    body = client.get("/api/metrics").json()
    assert body["total_requests"] == 2
    assert sum(body["by_sentiment"].values()) == 2
    assert sum(body["by_category"].values()) == 2
    assert body["first_request_at"] is not None
    assert body["last_request_at"] is not None


def test_openapi_available(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert "/api/contact" in resp.json()["paths"]
