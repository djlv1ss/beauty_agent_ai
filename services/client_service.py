from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Client, ConversationMessage


async def get_or_create_client(
    session: AsyncSession, telegram_id: int, first_name: str | None, language: str
) -> Client:
    client = (await session.execute(select(Client).where(Client.telegram_id == telegram_id))).scalar_one_or_none()
    if client is None:
        name = (first_name or "").strip()[:100] or None
        client = Client(telegram_id=telegram_id, name=name, language=language)
        session.add(client)
        await session.commit()
    return client


async def add_message(session: AsyncSession, client_id: int, role: str, content: str) -> None:
    session.add(ConversationMessage(client_id=client_id, role=role, content=content[:4000]))
    await session.flush()


async def recent_messages(session: AsyncSession, client_id: int, limit: int) -> list[ConversationMessage]:
    rows = (
        await session.execute(
            select(ConversationMessage)
            .where(ConversationMessage.client_id == client_id)
            .order_by(ConversationMessage.id.desc())
            .limit(limit)
        )
    ).scalars().all()
    return list(reversed(rows))


async def delete_client_data(session: AsyncSession, client: Client) -> str | None:
    """Mijozning barcha ma'lumotlarini o'chiradi. Rasm fayl nomini qaytaradi (keyin diskdan o'chiriladi)."""
    image = client.face_image
    await session.execute(delete(ConversationMessage).where(ConversationMessage.client_id == client.id))
    await session.delete(client)
    await session.commit()
    return image
