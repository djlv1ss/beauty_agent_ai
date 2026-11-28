from __future__ import annotations

import re
from typing import Any

from models import ConversationMessage
from models.schemas import ExtractionResult
from prompts import load_prompt
from services.llm_service import LLMService

_PHONE_CANDIDATE = re.compile(r"(?<![\w+])\+?\d[\d\s\-().]{7,17}\d(?!\w)")
_SKIN_TYPES = {"normal", "dry", "oily", "combination", "sensitive", "unknown"}


def normalize_phone(raw: str) -> str | None:
    """Telefon raqamini +XXXXXXXXXXXX ko'rinishiga keltiradi. Yaroqsiz bo'lsa None."""
    digits = re.sub(r"\D", "", raw)
    has_plus = raw.strip().startswith("+")
    if len(digits) == 9:                      # 90 123 45 67
        return "+998" + digits
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 11 and digits[0] in "78" and not has_plus:   # RU: 8 9xx..., 7 9xx...
        return "+7" + digits[1:]
    if has_plus and 10 <= len(digits) <= 15:
        return "+" + digits
    return None


def mask_phone(text: str) -> tuple[str | None, str]:
    """Matndan telefonni ajratadi va uni [telefon] bilan almashtiradi (LLM va DBga raqam ketmaydi)."""
    found: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        phone = normalize_phone(match.group(0))
        if phone:
            found.append(phone)
            return "[telefon]"
        return match.group(0)

    masked = _PHONE_CANDIDATE.sub(_sub, text)
    return (found[0] if found else None), masked


def _clean_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    name = re.sub(r"[^\w\s'’`\-]", "", value, flags=re.UNICODE).strip()
    if not (2 <= len(name) <= 60) or any(ch.isdigit() for ch in name) or "_" in name:
        return None
    return name


def _clean_age(value: Any) -> int | None:
    try:
        age = int(value)
    except (TypeError, ValueError):
        return None
    return age if 12 <= age <= 90 else None


def _clean_concerns(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        if isinstance(item, str):
            item = re.sub(r"\s+", " ", item).strip()
            if 2 <= len(item) <= 60 and item.lower() not in {c.lower() for c in out}:
                out.append(item)
    return out[:5]


class InfoExtractor:
    def __init__(self, llm: LLMService) -> None:
        self._llm = llm
        self._system = load_prompt("extraction_prompt")

    async def extract(self, profile: dict[str, Any], rows: list[ConversationMessage]) -> ExtractionResult:
        transcript = "\n".join(
            f"{'Mijoz' if r.role == 'user' else 'Konsultant'}: {r.content}" for r in rows[-4:]
        )
        latest = next((r.content for r in reversed(rows) if r.role == "user"), "")
        user_text = (
            f"Ma'lum ma'lumotlar: {profile}\n\n"
            f"Oxirgi yozishma:\n{transcript}\n\n"
            f"YANGI xabar (ma'lumotni shundan ajrating):\n{latest}"
        )
        data = await self._llm.extract_json(self._system, user_text)

        skin_type = data.get("skin_type")
        skin_type = skin_type.strip().lower() if isinstance(skin_type, str) else None
        language = data.get("language")
        return ExtractionResult(
            name=_clean_name(data.get("name")),
            age=_clean_age(data.get("age")),
            skin_type=skin_type if skin_type in _SKIN_TYPES else None,
            skin_concerns=_clean_concerns(data.get("skin_concerns")),
            language=language if language in {"uz", "ru"} else None,
        )
