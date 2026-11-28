from __future__ import annotations

from models import Client

REQUIRED_FIELDS: tuple[str, ...] = ("age", "skin_type", "skin_concerns", "phone", "face_image")

FIELD_HINTS: dict[str, str] = {
    "age": "yosh",
    "skin_type": "teri turi (bilmasa, rasm orqali baholanadi)",
    "skin_concerns": "teridagi asosiy muammo",
    "phone": "telefon raqami",
    "face_image": "yuz rasmi",
}


def missing_fields(client: Client) -> list[str]:
    return [f for f in REQUIRED_FIELDS if not getattr(client, f)]


def is_complete(client: Client) -> bool:
    return not missing_fields(client)
