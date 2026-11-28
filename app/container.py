from __future__ import annotations

from dataclasses import dataclass

from agent.beauty_agent import BeautyAgent
from bot.handlers import UpdateHandler
from config.settings import Settings
from database.session import get_session_factory
from services.image_storage import ImageStorage
from services.llm_service import LLMService
from services.perfectcorp_service import PerfectCorpService
from services.telegram_service import TelegramService


@dataclass
class Container:
    telegram: TelegramService
    llm: LLMService
    images: ImageStorage
    agent: BeautyAgent
    handler: UpdateHandler
    perfect: PerfectCorpService | None = None

    async def aclose(self) -> None:
        await self.telegram.aclose()
        await self.llm.aclose()
        if self.perfect:
            await self.perfect.aclose()


def build_container(settings: Settings) -> Container:
    telegram = TelegramService(settings.telegram_bot_token.get_secret_value())
    llm = LLMService(
        api_key=settings.anthropic_api_key.get_secret_value(),
        model=settings.llm_model,
        extraction_model=settings.extraction_model,
    )
    images = ImageStorage(settings.image_storage_dir, settings.image_encryption_key.get_secret_value())
    perfect = (
        PerfectCorpService(
            api_key=settings.perfectcorp_api_key.get_secret_value(),
            base_url=settings.perfectcorp_base_url,
            version=settings.perfectcorp_skin_version,
            concerns=settings.perfectcorp_concern_list,
            timeout_s=settings.perfectcorp_timeout_s,
        )
        if settings.perfectcorp_enabled
        else None
    )
    agent = BeautyAgent(llm, images, settings, perfect)
    handler = UpdateHandler(telegram, agent, get_session_factory(), settings, images)
    return Container(telegram=telegram, llm=llm, images=images, agent=agent, handler=handler, perfect=perfect)
