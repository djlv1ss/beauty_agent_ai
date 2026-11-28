from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api import router
from app.container import build_container
from app.logging_config import configure_logging
from config.settings import get_settings
from database.session import dispose_engine, init_db

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    await init_db()
    container = build_container(settings)
    app.state.container = container

    if settings.webhook_url:
        await container.telegram.set_webhook(
            settings.webhook_url, settings.telegram_webhook_secret.get_secret_value()
        )
        log.info("Telegram webhook o'rnatildi")
    else:
        log.warning("PUBLIC_BASE_URL bo'sh: webhook o'rnatilmadi (lokal uchun `python -m bot.polling` ishlating)")
    try:
        yield
    finally:
        await container.aclose()
        await dispose_engine()


def create_app() -> FastAPI:
    production = get_settings().is_production
    app = FastAPI(
        title="AI Beauty Consultant",
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    app.include_router(router)
    return app
