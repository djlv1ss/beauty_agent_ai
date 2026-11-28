from __future__ import annotations

import logging

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from config.services_catalog import BeautyService, catalog_for_prompt, get_service
from config.settings import Settings
from models import Client
from models.schemas import AnalysisResult, ExtractionResult
from prompts import load_prompt
from services.client_service import add_message, recent_messages
from services.image_storage import ImageStorage, ImageStorageError, InvalidImageError
from services.llm_service import LLMError, LLMService
from services.perfectcorp_service import PerfectCorpError, PerfectCorpPhotoError, PerfectCorpService, SkinScores

from agent.extractor import InfoExtractor, mask_phone, normalize_phone
from agent.messages import t
from agent.prompt_builder import build_conversation_system, build_history_messages
from agent.state import is_complete

log = logging.getLogger(__name__)

LANG_LABEL = {"uz": "o'zbek (lotin imlosi)", "ru": "rus"}


class BeautyAgent:
    """Suhbat + ma'lumot ajratish + rasm tahlili + katalogdan tavsiya.

    Har bir metod mijozga yuboriladigan xabarlar ro'yxatini (list[str]) qaytaradi.
    """

    def __init__(
        self,
        llm: LLMService,
        images: ImageStorage,
        settings: Settings,
        perfect: PerfectCorpService | None = None,
    ) -> None:
        self._perfect = perfect
        self._llm = llm
        self._images = images
        self._settings = settings
        self._extractor = InfoExtractor(llm)

    # ------------------------------------------------------------------ entrypoints
    async def on_start(self, session: AsyncSession, client: Client) -> list[str]:
        await add_message(session, client.id, "user", "[/start]")
        await session.commit()
        return await self._converse(session, client, event="start")

    async def on_text(self, session: AsyncSession, client: Client, text: str) -> list[str]:
        phone, masked = mask_phone(text)  # raqam LLMga ham, suhbat tarixiga ham ketmaydi
        if phone:
            client.phone = phone
        await add_message(session, client.id, "user", masked)
        await session.commit()
        await self._extract_and_apply(session, client)
        return await self._next_step(session, client)

    async def on_contact(self, session: AsyncSession, client: Client, raw_phone: str) -> list[str]:
        phone = normalize_phone(raw_phone if raw_phone.startswith("+") else "+" + raw_phone.lstrip("+"))
        if not phone:
            return [t(client.language, "phone_invalid")]
        client.phone = phone
        await add_message(session, client.id, "user", "[Mijoz telefon raqamini yubordi]")
        await session.commit()
        return await self._next_step(session, client)

    async def on_photo(self, session: AsyncSession, client: Client, raw: bytes) -> list[str]:
        try:
            filename = await self._images.save(raw)
        except InvalidImageError:
            return [t(client.language, "photo_invalid", mb=self._settings.max_image_mb)]

        old = client.face_image
        client.face_image = filename
        client.ai_analysis = None       # yangi rasm = yangi tahlil
        client.recommendation = None
        await add_message(session, client.id, "user", "[Mijoz yuz rasmini yubordi]")
        await session.commit()
        await self._images.delete(old)
        return await self._next_step(session, client, event="photo_received")

    # ------------------------------------------------------------------ flow
    async def _next_step(self, session: AsyncSession, client: Client, event: str | None = None) -> list[str]:
        if is_complete(client) and client.ai_analysis is None:
            return await self._analyze(session, client)
        return await self._converse(session, client, event=event)

    async def _extract_and_apply(self, session: AsyncSession, client: Client) -> None:
        rows = await recent_messages(session, client.id, 4)
        profile = {
            "name": client.name,
            "age": client.age,
            "skin_type": client.skin_type,
            "skin_concerns": client.skin_concerns,
            "phone_received": bool(client.phone),
        }
        try:
            result = await self._extractor.extract(profile, rows)
        except LLMError as exc:
            log.warning("extraction failed: %s", exc)
            return
        self._apply(client, result)
        await session.commit()

    @staticmethod
    def _apply(client: Client, ex: ExtractionResult) -> None:
        if ex.name:
            client.name = ex.name
        if ex.age:
            client.age = ex.age
        if ex.skin_type and not (ex.skin_type == "unknown" and client.skin_type):
            client.skin_type = ex.skin_type
        if ex.skin_concerns:
            existing = [c.strip() for c in (client.skin_concerns or "").split(",") if c.strip()]
            known = {c.lower() for c in existing}
            for concern in ex.skin_concerns:
                if concern.lower() not in known:
                    existing.append(concern)
                    known.add(concern.lower())
            client.skin_concerns = ", ".join(existing)[:500]
        if ex.language:
            client.language = ex.language

    # ------------------------------------------------------------------ conversation
    async def _converse(self, session: AsyncSession, client: Client, event: str | None = None) -> list[str]:
        rows = await recent_messages(session, client.id, self._settings.history_limit)
        system = build_conversation_system(client, event, self._settings)
        try:
            reply = await self._llm.chat(system, build_history_messages(rows), max_tokens=500)
        except LLMError as exc:
            log.error("conversation LLM failed: %s", exc)
            return [t(client.language, "llm_error")]
        await add_message(session, client.id, "assistant", reply)
        await session.commit()
        return [reply]

    # ------------------------------------------------------------------ vision analysis
    async def _reject_photo(self, session: AsyncSession, client: Client, message: str) -> list[str]:
        """Rasm yaroqsiz: o'chiramiz va mijozdan yangisini so'raymiz."""
        await self._images.delete(client.face_image)
        client.face_image = None
        client.ai_analysis = None
        await add_message(session, client.id, "assistant", message)
        await session.commit()
        return [message]

    async def _analyze(self, session: AsyncSession, client: Client) -> list[str]:
        lang = client.language
        system = (
            load_prompt("analysis_prompt")
            .replace("{{catalog}}", catalog_for_prompt(include_price=False))
            .replace("{{language}}", LANG_LABEL.get(lang, LANG_LABEL["uz"]))
        )
        try:
            image = await self._images.load(client.face_image or "")
        except ImageStorageError as exc:
            log.error("image load failed: %s", exc)
            return [t(lang, "analysis_failed")]

        # 1-bosqich: Perfect Corp obyektiv ballari (xato bo'lsa, faqat LLM-vision bilan davom etamiz)
        scores: SkinScores | None = None
        if self._perfect:
            try:
                scores = await self._perfect.analyze(image)
            except PerfectCorpPhotoError:
                return await self._reject_photo(session, client, t(lang, "retake_photo"))
            except PerfectCorpError as exc:
                log.warning("Perfect Corp failed, LLM-only fallback: %s", exc)

        # 2-bosqich: vision LLM rasm + ballar + katalog asosida xulosa va tavsiya beradi
        user_text = (
            "Mijoz ma'lumotlari:\n"
            f"- Yosh: {client.age}\n"
            f"- O'zi aytgan teri turi: {client.skin_type}\n"
            f"- Asosiy muammolar: {client.skin_concerns}\n\n"
            + (scores.as_prompt_text() if scores else "")
            + "Ilova qilingan yuz rasmini tahlil qiling va faqat JSON qaytaring."
        )
        try:
            raw = await self._llm.analyze_image(system, user_text, image)
            result = AnalysisResult.model_validate(raw)
        except (LLMError, ValidationError) as exc:
            log.error("image analysis failed: %s", type(exc).__name__)
            return [t(lang, "analysis_failed")]

        if result.is_unusable:
            message = result.client_message.strip() or t(lang, "retake_photo")
            return await self._reject_photo(session, client, message)

        # Faqat katalogdagi xizmatlar (id bo'yicha tekshiriladi)
        picked: list[tuple[BeautyService, str]] = []
        seen: set[str] = set()
        for rec in result.recommended_services:
            service = get_service(rec.service_id)
            if service and service.id not in seen:
                seen.add(service.id)
                picked.append((service, rec.reason.strip()[:200]))
            if len(picked) == 3:
                break

        first = result.client_message.strip() or result.summary.strip()
        second_parts = [self._format_services(lang, picked) if picked else t(lang, "no_services")]
        if result.see_specialist:
            second_parts.append(t(lang, "specialist_note"))
        second_parts.append(t(lang, "disclaimer"))
        second = "\n\n".join(second_parts)

        client.ai_analysis = {**result.model_dump(), "perfectcorp": scores.to_dict() if scores else None}
        client.recommendation = (first + "\n\n" + second).strip()
        await add_message(session, client.id, "assistant", client.recommendation)
        await session.commit()
        return [m for m in (first, second) if m]

    @staticmethod
    def _format_services(lang: str, items: list[tuple[BeautyService, str]]) -> str:
        lines = [t(lang, "services_header")]
        for i, (svc, reason) in enumerate(items, 1):
            price = (
                f"{svc.price_uzs:,}".replace(",", " ") + " " + t(lang, "currency")
                if svc.price_uzs
                else t(lang, "price_on_request")
            )
            line = f"{i}. {svc.name}: {price}"
            if svc.duration_min:
                line += f" ({svc.duration_min} {t(lang, 'minutes')})"
            if reason:
                line += f"\n   {reason}"
            lines.append(line)
        return "\n".join(lines)
