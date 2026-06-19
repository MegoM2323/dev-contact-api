#!/usr/bin/env bash
# Примеры запросов к dev-contact-api через curl.
# Перед запуском поднимите сервис: uvicorn app.main:app  (или docker compose up).
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"

echo "== Health =="
curl -sS "${BASE_URL}/api/health" | python3 -m json.tool

echo
echo "== Отправка корректной заявки =="
curl -sS -X POST "${BASE_URL}/api/contact" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Иван Петров",
    "phone": "+7 (999) 123-45-67",
    "email": "ivan@example.com",
    "comment": "Здравствуйте! Хочу обсудить возможное сотрудничество по проекту."
  }' | python3 -m json.tool

echo
echo "== Негативное обращение (анализ тональности) =="
curl -sS -X POST "${BASE_URL}/api/contact" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Мария",
    "phone": "+79990001122",
    "email": "maria@example.com",
    "comment": "Всё работает ужасно, постоянные баги и ошибки, я разочарована"
  }' | python3 -m json.tool

echo
echo "== Некорректные данные (ожидается 422) =="
curl -sS -X POST "${BASE_URL}/api/contact" \
  -H "Content-Type: application/json" \
  -d '{"name": "А", "phone": "123", "email": "не-email", "comment": "ок"}' | python3 -m json.tool

echo
echo "== Статистика обращений =="
curl -sS "${BASE_URL}/api/metrics" | python3 -m json.tool
