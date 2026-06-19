# Dev Contact API

Backend-сервис формы обратной связи для лендинг-презентации разработчика. Принимает заявки через REST API, выполняет AI-анализ обращений (тональность + классификация типа) с обязательным graceful fallback, отправляет email-уведомления, защищён rate limiting и ведёт структурированное логирование и статистику.

## Содержание

- [Стек](#стек)
- [Архитектура](#архитектура)
- [Запуск](#запуск)
- [Эндпоинты](#эндпоинты)
- [AI-интеграция](#ai-интеграция)
- [Хранение данных](#хранение-данных)
- [Rate limiting](#rate-limiting)
- [Email](#email)
- [Тесты](#тесты)
- [Примеры запросов](#примеры-запросов)
- [Что сделано с помощью AI](#что-сделано-с-помощью-ai)

## Стек

- **Python 3.9+** (разработка и тесты — на 3.12/3.14), **FastAPI** + **Uvicorn**
- **Pydantic v2** / **pydantic-settings** — валидация и конфигурация из `.env`
- **Anthropic SDK** — AI-провайдер, с локальным fallback
- **Jinja2** — HTML-шаблоны писем
- Хранилище: файловая система (JSON/JSONL) либо опциональный **SQLite** через слой репозитория
- **pytest** — тесты
- **Docker** + **docker-compose**

## Архитектура

Слоистая архитектура: маршруты → сервисы → репозитории.

```
app/
├── main.py                  # сборка FastAPI: CORS, middleware-логирование, роутеры, error handler
├── core/
│   ├── config.py            # настройки из .env (pydantic-settings)
│   ├── logging.py           # structured JSON-логирование в файл (ротация) + stdout
│   ├── dependencies.py      # dependency injection (синглтоны сервисов и репозитория)
│   └── exceptions.py        # глобальные обработчики ошибок и корректные HTTP-статусы
├── routers/
│   ├── contact.py           # POST /api/contact
│   └── system.py            # GET /api/health, GET /api/metrics
├── services/
│   ├── contact_service.py   # оркестрация: анализ → письма → сохранение
│   ├── ai_service.py        # AI-анализ + graceful fallback на локальные правила
│   ├── email_service.py     # SMTP-отправка (владельцу + копия), graceful degradation
│   └── rate_limiter.py      # файловый rate limiter по IP, скользящее окно
├── repositories/
│   ├── base.py              # абстрактный контракт хранилища
│   ├── json_repository.py   # файловое хранилище (JSON/JSONL)
│   └── sqlite_repository.py # опциональный SQLite (параметризованные запросы, индексы)
├── schemas/contact.py       # pydantic-модели запросов/ответов (DTO)
├── prompts/sentiment.py     # промпты и JSON-схема для AI (вынесены отдельно)
└── templates/emails.py      # HTML-шаблоны писем
```

Поток обработки `POST /api/contact`: rate limiting по IP → валидация (pydantic) → AI-анализ обращения (или fallback) → отправка писем (или логирование при недоступности SMTP) → сохранение записи и обновление статистики в репозитории → DTO-ответ.

## Запуск

### Вариант 1 — Docker (рекомендуется)

```bash
cp .env.example .env          # при необходимости заполните ключи/SMTP
docker compose up --build
```

Сервис будет доступен на `http://localhost:8000`. Swagger UI — `http://localhost:8000/docs`.

Данные (логи, статистика, rate-limit, SQLite) сохраняются в Docker-томе `app-data`.

### Вариант 2 — локально в venv

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Сервис работает «из коробки» без ключей: `AI_PROVIDER=none` (локальный анализ) и `SMTP_ENABLED=false` (письма не отправляются, статус корректный).

## Эндпоинты

OpenAPI/Swagger генерируется автоматически: `/docs`, `/redoc`, `/openapi.json`.

### `POST /api/contact`

Принимает заявку с формы обратной связи.

Тело запроса:

| Поле      | Тип    | Ограничения                          |
|-----------|--------|--------------------------------------|
| `name`    | string | 2–100 символов                       |
| `phone`   | string | 7–20 символов, формат телефона, 7–18 цифр |
| `email`   | string | валидный email                       |
| `comment` | string | 5–2000 символов                      |

Ответ `201 Created`:

```json
{
  "status": "accepted",
  "request_id": "5b39e1aab1654e53b1fb46c099dffcd5",
  "received_at": "2026-06-19T21:41:24.649641+00:00",
  "analysis": {
    "sentiment": "positive",
    "category": "collaboration",
    "confidence": 0.7,
    "source": "fallback"
  },
  "email": {
    "owner_sent": false,
    "copy_sent": false,
    "detail": "SMTP отключён (SMTP_ENABLED=false)"
  }
}
```

Коды ответов:

- `201` — заявка принята и обработана
- `422` — ошибка валидации (с описанием полей)
- `429` — превышен лимит запросов (заголовок `Retry-After`)
- `500` — внутренняя ошибка (единый формат через глобальный error handler)

### `GET /api/health`

```json
{ "status": "ok", "version": "1.0.0", "ai_provider": "none", "smtp_enabled": false }
```

### `GET /api/metrics`

```json
{
  "total_requests": 12,
  "by_sentiment": { "positive": 7, "neutral": 3, "negative": 2 },
  "by_category": { "collaboration": 5, "question": 4, "bug_report": 3 },
  "emails_sent": 24,
  "email_failures": 0,
  "rate_limited": 1,
  "first_request_at": "2026-06-19T20:00:00+00:00",
  "last_request_at": "2026-06-19T21:41:24+00:00"
}
```

## AI-интеграция

**Что и зачем.** Каждое обращение анализируется на бэкенде: определяется тональность (`positive | neutral | negative`) и тип обращения (`question | feedback | bug_report | collaboration | spam | other`). Это позволяет владельцу приоритизировать ответы (например, негативные баг-репорты — в первую очередь) и видеть структуру входящего потока через `/api/metrics`.

**Провайдер.** Настраивается через `.env`: `AI_PROVIDER=anthropic|none`, ключ `AI_API_KEY`, модель `AI_MODEL`. Модель просят вернуть ответ строго в формате JSON по заданной схеме; полученный JSON надёжно парсится и валидируется. При любой ошибке (невалидный ответ, отсутствие ключа, недоступность провайдера) — graceful fallback на локальный лексический анализатор.

**Промпты** вынесены в отдельный модуль `app/prompts/sentiment.py` (системный промпт, шаблон пользовательского промпта, JSON-схема ответа) — это упрощает правку и версионирование.

**Graceful fallback (обязателен).** Если ключ не задан, провайдер недоступен или вернул ошибку — сервис автоматически переключается на локальный лексический анализатор на правилах (словари позитивных/негативных слов и ключевых слов категорий, RU+EN). Сервис **никогда не падает** из-за AI: в ответе поле `analysis.source` показывает `ai` или `fallback`. Благодаря этому приложение полностью работоспособно без какого-либо ключа.

## Хранение данных

Файловая система (без обязательной БД), через слой репозитория:

- **Логи** — `data/requests.log`, structured JSON, ротация (5 МБ × 3 файла). Логируется каждый HTTP-запрос (метод, путь, статус, время) и ключевые операции с контекстом.
- **Статистика** — `data/metrics.json` (агрегаты) и `data/contacts.jsonl` (построчно сами заявки).
- **Rate-limit** — `data/rate_limit.json` (таймстемпы запросов по IP).

**Опциональный SQLite.** При `USE_SQLITE=true` заявки и счётчики хранятся в SQLite (`SQLITE_PATH`) через тот же интерфейс репозитория: параметризованные запросы, индексы на `sentiment`/`category`/`created_at`, транзакции, UNIQUE на `request_id`.

## Rate limiting

Файловый, по IP, со скользящим окном. Параметры в `.env`: `RATE_LIMIT_MAX_REQUESTS` (по умолчанию 5) и `RATE_LIMIT_WINDOW_SECONDS` (60). При превышении — `429` с заголовком `Retry-After`; счётчик отражается в `/api/metrics`. IP определяется с учётом `X-Forwarded-For` (за обратным прокси).

## Email

SMTP-конфигурация из `.env` (`SMTP_*`, `OWNER_EMAIL`). Отправляются два HTML-письма: уведомление владельцу и копия пользователю. При недоступности SMTP сервис **не падает** — ошибка логируется, в ответе возвращается корректный статус доставки (`email.owner_sent`/`copy_sent`/`detail`), а сбои учитываются в `email_failures`. При `SMTP_ENABLED=false` письма не отправляются (удобно для локальной разработки).

## Тесты

```bash
source venv/bin/activate
pytest -q
```

Покрытие: валидация полей, rate limit (срабатывание и счётчик), AI fallback (детект тональности + graceful degradation при сбое провайдера), health/metrics, SQLite-репозиторий, доступность OpenAPI. Все тесты зелёные.

## Примеры запросов

- curl: `examples/curl.sh` (`BASE_URL=http://localhost:8000 bash examples/curl.sh`)
- Postman: `postman/dev-contact-api.postman_collection.json`

Минимальный пример:

```bash
curl -X POST http://localhost:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{"name":"Иван Петров","phone":"+7 999 123-45-67","email":"ivan@example.com","comment":"Хочу обсудить сотрудничество по проекту."}'
```

## Что сделано с помощью AI

При разработке сервиса AI-ассистент использовался как инструмент ускорения: генерация бойлерплейта (структура пакетов, заготовки pydantic-схем, Docker-конфигурация) и черновиков тестов. Вся бизнес-логика — поток обработки заявки, контракт слоя репозитория, схема graceful fallback для AI и email, файловый rate limiter, обработка ошибок и формат логирования — спроектирована, проверена и доработана вручную; код прочитан, протестирован (`pytest`, зелёный прогон) и приведён к единому стилю. AI применялся для рутинной части, ответственность за архитектурные решения и корректность — на кандидате.
