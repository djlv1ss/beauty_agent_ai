from __future__ import annotations

from typing import Any

import httpx


class TelegramError(Exception):
    """Xabarda hech qachon token yoki URL bo'lmaydi."""


class FileTooLargeError(TelegramError):
    pass


def _split_text(text: str, limit: int = 4000) -> list[str]:
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks


class TelegramService:
    def __init__(self, token: str) -> None:
        self._api = f"https://api.telegram.org/bot{token}"
        self._files = f"https://api.telegram.org/file/bot{token}"
        self._http = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0))

    async def _call(self, method: str, payload: dict[str, Any] | None = None, timeout: float | None = None) -> Any:
        try:
            resp = await self._http.post(
                f"{self._api}/{method}",
                json=payload or {},
                timeout=timeout if timeout is not None else httpx.USE_CLIENT_DEFAULT,
            )
        except httpx.HTTPError as exc:
            raise TelegramError(f"{method}: network error ({type(exc).__name__})") from None
        try:
            data = resp.json()
        except ValueError:
            raise TelegramError(f"{method}: invalid response (HTTP {resp.status_code})") from None
        if not data.get("ok"):
            raise TelegramError(f"{method}: {data.get('description', 'error')} (code {data.get('error_code')})")
        return data["result"]

    async def send_message(self, chat_id: int, text: str) -> None:
        for chunk in _split_text(text):
            if chunk:
                await self._call("sendMessage", {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True})

    async def send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        await self._call("sendChatAction", {"chat_id": chat_id, "action": action})

    async def download_file(self, file_id: str, max_bytes: int) -> bytes:
        info = await self._call("getFile", {"file_id": file_id})
        size = info.get("file_size")
        if isinstance(size, int) and size > max_bytes:
            raise FileTooLargeError("file too large")
        path = info.get("file_path")
        if not path:
            raise TelegramError("getFile: no file_path")
        try:
            resp = await self._http.get(f"{self._files}/{path}")
        except httpx.HTTPError as exc:
            raise TelegramError(f"download: network error ({type(exc).__name__})") from None
        if resp.status_code != 200:
            raise TelegramError(f"download: HTTP {resp.status_code}")
        if len(resp.content) > max_bytes:
            raise FileTooLargeError("file too large")
        return resp.content

    async def set_webhook(self, url: str, secret_token: str) -> None:
        await self._call(
            "setWebhook",
            {
                "url": url,
                "secret_token": secret_token,
                "allowed_updates": ["message"],
                "max_connections": 20,
            },
        )

    async def delete_webhook(self, drop_pending_updates: bool = False) -> None:
        await self._call("deleteWebhook", {"drop_pending_updates": drop_pending_updates})

    async def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return await self._call("getUpdates", payload, timeout=timeout + 10)

    async def aclose(self) -> None:
        await self._http.aclose()
