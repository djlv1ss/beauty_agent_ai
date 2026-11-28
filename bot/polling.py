"""Lokal ishlab chiqish uchun long-polling rejimi (ngrok/domen kerak emas).

Ishga tushirish:  python -m bot.polling
Webhook o'rnatilgan bo'lsa, u o'chiriladi.
"""
from __future__ import annotations

import asyncio
import logging

from app.container import build_container
from app.logging_config import configure_logging
from config.settings import get_settings
from database.session import dispose_engine, init_db
from services.telegram_service import TelegramError

log = logging.getLogger("polling")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    await init_db()
    container = build_container(settings)
    await container.telegram.delete_webhook()
    log.info("Polling boshlandi (to'xtatish: Ctrl+C)")

    tasks: set[asyncio.Task[None]] = set()
    offset: int | None = None
    try:
        while True:
            try:
                updates = await container.telegram.get_updates(offset)
            except TelegramError as exc:
                log.warning("getUpdates failed: %s", exc)
                await asyncio.sleep(3)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                task = asyncio.create_task(container.handler.process_update(update))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
    finally:
        await container.aclose()
        await dispose_engine()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
