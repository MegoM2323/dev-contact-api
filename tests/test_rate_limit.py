"""Тесты rate limiting по IP."""


def test_rate_limit_blocks_after_threshold(client, valid_payload):
    # Лимит в тестовом окружении = 3 запроса / 60 сек.
    for i in range(3):
        resp = client.post("/api/contact", json=valid_payload)
        assert resp.status_code == 201, f"запрос {i} должен пройти"

    blocked = client.post("/api/contact", json=valid_payload)
    assert blocked.status_code == 429
    assert blocked.json()["error"] == "Слишком много запросов"
    assert "Retry-After" in blocked.headers


def test_rate_limited_counter_in_metrics(client, valid_payload):
    for _ in range(3):
        client.post("/api/contact", json=valid_payload)
    client.post("/api/contact", json=valid_payload)  # этот заблокирован

    metrics = client.get("/api/metrics").json()
    assert metrics["rate_limited"] >= 1
