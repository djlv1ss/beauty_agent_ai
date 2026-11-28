from __future__ import annotations

import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from config.settings import get_settings

log = logging.getLogger(__name__)
router = APIRouter()

MAX_BODY_BYTES = 1_000_000


@router.get("/health", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/telegram/webhook", include_in_schema=False)
async def telegram_webhook(
    request: Request,
    background: BackgroundTasks,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    expected = get_settings().telegram_webhook_secret.get_secret_value()
    provided = x_telegram_bot_api_secret_token or ""
    if not hmac.compare_digest(provided.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="forbidden")

    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="payload too large")
    try:
        update = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid json") from None
    if not isinstance(update, dict) or not isinstance(update.get("update_id"), int):
        raise HTTPException(status_code=400, detail="invalid update")

    # Telegramga darhol 200 qaytaramiz; ishlov fon rejimida bajariladi (retry'lar kamayadi)
    background.add_task(request.app.state.container.handler.process_update, update)
    return {"ok": True}
