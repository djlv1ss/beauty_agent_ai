from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict, deque
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent.beauty_agent import BeautyAgent
from agent.messages import t
from config.settings import Settings
from models import Client, ProcessedUpdate
from services.client_service import delete_client_data, get_or_create_client
from services.telegram_service import FileTooLargeError, TelegramError, TelegramService

log = logging.getLogger(__name__)


class UpdateHandler:
    """Telegram update'ni qabul qiladi, validatsiya qiladi va agentga uzatadi."""

    def __init__(
        self,
        telegram: TelegramService,
        agent: BeautyAgent,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        images: Any,
    ) -> None:
        self._tg = telegram
        self._agent = agent
        self._session_factory = session_factory
        self._settings = settings
        self._images = images
        self._locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._hits: dict[int, deque[float]] = defaultdict(deque)

    async def process_update(self, update: dict[str, Any]) -> None:
        try:
            await self._process(update)
        except Exception:  # noqa: BLE001 - webhook hech qachon yiqilmasligi kerak
            log.exception("update processing failed (update_id=%s)", update.get("update_id"))

    # ------------------------------------------------------------------ internals
    async def _process(self, update: dict[str, Any]) -> None:
        message = update.get("message")
        if not isinstance(message, dict):
            return
        chat = message.get("chat") or {}
        sender = message.get("from") or {}
        if chat.get("type") != "private" or sender.get("is_bot"):
            return
        telegram_id, chat_id = sender.get("id"), chat.get("id")
        if not isinstance(telegram_id, int) or not isinstance(chat_id, int):
            return

        async with self._locks[telegram_id]:  # bir mijozning xabarlari ketma-ket ishlanadi
            async with self._session_factory() as session:
                if not await self._claim_update(session, update.get("update_id")):
                    return
                default_lang = "ru" if str(sender.get("language_code") or "").startswith("ru") else "uz"
                client = await get_or_create_client(session, telegram_id, sender.get("first_name"), default_lang)
                if self._rate_limited(telegram_id):
                    await self._send(chat_id, [t(client.language, "rate_limited")])
                    return
                await self._dispatch(session, client, chat_id, message)

    async def _claim_update(self, session: AsyncSession, update_id: Any) -> bool:
        if not isinstance(update_id, int):
            return True
        stmt = (
            pg_insert(ProcessedUpdate)
            .values(update_id=update_id)
            .on_conflict_do_nothing()
            .returning(ProcessedUpdate.update_id)
        )
        claimed = (await session.execute(stmt)).scalar_one_or_none() is not None
        await session.commit()
        return claimed

    def _rate_limited(self, telegram_id: int) -> bool:
        now = time.monotonic()
        hits = self._hits[telegram_id]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self._settings.rate_limit_per_minute:
            return True
        hits.append(now)
        return False

    async def _dispatch(self, session: AsyncSession, client: Client, chat_id: int, message: dict[str, Any]) -> None:
        lang = client.language
        text = message.get("text")

        if isinstance(text, str):
            text = text.strip()
            if text.startswith("/"):
                await self._command(session, client, chat_id, text)
                return
            if not text:
                return
            if len(text) > self._settings.max_text_length:
                await self._send(chat_id, [t(lang, "too_long")])
                return
            await self._typing(chat_id)
            await self._send(chat_id, await self._agent.on_text(session, client, text))
            return

        file_id = self._image_file_id(message)
        if file_id:
            await self._typing(chat_id, "upload_photo")
            try:
                raw = await self._tg.download_file(file_id, self._settings.max_image_bytes)
            except FileTooLargeError:
                await self._send(chat_id, [t(lang, "photo_invalid", mb=self._settings.max_image_mb)])
                return
            except TelegramError as exc:
                log.warning("photo download failed: %s", exc)
                await self._send(chat_id, [t(lang, "photo_download_failed")])
                return
            await self._typing(chat_id)
            await self._send(chat_id, await self._agent.on_photo(session, client, raw))
            return

        contact = message.get("contact")
        if isinstance(contact, dict) and isinstance(contact.get("phone_number"), str):
            await self._typing(chat_id)
            await self._send(chat_id, await self._agent.on_contact(session, client, contact["phone_number"]))
            return

        await self._send(chat_id, [t(lang, "unsupported")])

    @staticmethod
    def _image_file_id(message: dict[str, Any]) -> str | None:
        photos = message.get("photo")
        if isinstance(photos, list) and photos and isinstance(photos[-1], dict):
            return photos[-1].get("file_id")  # eng katta o'lcham oxirida
        doc = message.get("document")
        if isinstance(doc, dict) and str(doc.get("mime_type", "")).startswith("image/"):
            return doc.get("file_id")
        return None

    async def _command(self, session: AsyncSession, client: Client, chat_id: int, text: str) -> None:
        command = text.split()[0].split("@")[0].lower()
        if command == "/start":
            await self._typing(chat_id)
            await self._send(chat_id, await self._agent.on_start(session, client))
        elif command == "/delete":
            lang = client.language
            image = await delete_client_data(session, client)
            await self._images.delete(image)
            await self._send(chat_id, [t(lang, "data_deleted")])
        else:
            await self._send(chat_id, [t(client.language, "unsupported")])

    async def _typing(self, chat_id: int, action: str = "typing") -> None:
        try:
            await self._tg.send_chat_action(chat_id, action)
        except TelegramError:
            pass

    async def _send(self, chat_id: int, texts: list[str]) -> None:
        for i, text in enumerate(texts):
            if i:
                await self._typing(chat_id)
                await asyncio.sleep(0.8)
            try:
                await self._tg.send_message(chat_id, text)
            except TelegramError as exc:
                log.warning("send_message failed: %s", exc)
                return
