from __future__ import annotations

from config.services_catalog import catalog_for_prompt
from config.settings import Settings
from models import Client
from models.client import ConversationMessage
from prompts import load_prompt

from agent.state import FIELD_HINTS, missing_fields

EVENT_NOTES: dict[str, str] = {
    "start": (
        "Mijoz /start bosdi. Iliq salomlashing, o'zingizni qisqa tanishtiring (salon beauty konsultanti) "
        "va teri bo'yicha nima bezovta qilayotganini so'rang. Agar mijozni allaqachon bilsangiz, "
        "ismi bilan qaytganini iliq kutib oling va nima yordam kerakligini so'rang."
    ),
    "photo_received": (
        "Mijoz yuz rasmini yubordi va u qabul qilindi. Qisqa minnatdorchilik bildiring. "
        "Agar yetishmayotgan ma'lumot bo'lsa, bittasini tabiiy so'rang."
    ),
}


def build_history_messages(rows: list[ConversationMessage]) -> list[dict[str, str]]:
    """Rollar almashinishini ta'minlaydi (Anthropic API talabi): ketma-ket bir xil rollar birlashtiriladi."""
    merged: list[dict[str, str]] = []
    for row in rows:
        if merged and merged[-1]["role"] == row.role:
            merged[-1]["content"] += "\n" + row.content
        else:
            merged.append({"role": row.role, "content": row.content})
    while merged and merged[0]["role"] != "user":
        merged.pop(0)
    if not merged or merged[-1]["role"] != "user":
        merged.append({"role": "user", "content": "(suhbatni davom ettiring)"})
    return merged


def build_conversation_system(client: Client, event: str | None, settings: Settings) -> str:
    contact_note = f" ({settings.salon_contact})" if settings.salon_contact else ""
    base = (
        load_prompt("system_prompt")
        .replace("{{salon_name}}", settings.salon_name)
        .replace("{{salon_contact_note}}", contact_note)
        .replace("{{catalog}}", catalog_for_prompt(include_price=True))
    )

    missing = [FIELD_HINTS[f] for f in missing_fields(client)]
    state = [
        "## Joriy holat (faqat siz uchun, mijozga ko'rsatmang)",
        f"- Ism: {client.name or 'noma`lum'}",
        f"- Yosh: {client.age or 'noma`lum'}",
        f"- Teri turi: {client.skin_type or 'noma`lum'}",
        f"- Teri muammolari: {client.skin_concerns or 'noma`lum'}",
        f"- Telefon: {'olingan' if client.phone else 'yo`q'}",
        f"- Yuz rasmi: {'olingan' if client.face_image else 'yo`q'}",
        f"- Hali yetishmayotgan: {', '.join(missing) if missing else 'hech narsa'}",
        f"- Mijoz tili: {client.language}",
        f"- Rasm tahlili: {'bajarilgan' if client.ai_analysis else 'hali yo`q'}",
    ]
    if client.recommendation:
        state.append(f"- Mijozga yuborilgan tavsiya:\n{client.recommendation[:1500]}")
    if event and event in EVENT_NOTES:
        state.append(f"- Hozirgi vaziyat: {EVENT_NOTES[event]}")
    return base + "\n\n" + "\n".join(state)
