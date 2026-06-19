"""Точка входа FastAPI-приложения dev-contact-api."""
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.routers import contact, system


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_file)
    logger = get_logger("app")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend-сервис формы обратной связи для лендинга разработчика. "
            "REST API с валидацией, AI-анализом обращений (с graceful fallback), "
            "rate limiting, email-уведомлениями и статистикой."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """Логирует каждый HTTP-запрос со временем обработки."""
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "HTTP-запрос",
            extra={"context": {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": elapsed_ms,
            }},
        )
        return response

    register_exception_handlers(app)
    app.include_router(contact.router)
    app.include_router(system.router)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"service": settings.app_name, "docs": "/docs", "health": "/api/health"}

    logger.info(
        "Сервис запущен",
        extra={"context": {"ai_provider": settings.ai_provider, "smtp_enabled": settings.smtp_enabled,
                           "storage": "sqlite" if settings.use_sqlite else "json"}},
    )
    return app


app = create_app()
