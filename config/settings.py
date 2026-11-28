from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SECRET_RE = re.compile(r"^[A-Za-z0-9_-]{16,256}$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"

    telegram_bot_token: SecretStr
    telegram_webhook_secret: SecretStr
    public_base_url: str = ""

    database_url: str

    anthropic_api_key: SecretStr
    llm_model: str = "claude-sonnet-5-5"
    extraction_model: str = "claude-haiku-5-5"

    # Perfect Corp (YouCam) AI Skin Analysis. Kalit bo'sh bo'lsa, faqat LLM-vision ishlaydi.
    perfectcorp_api_key: SecretStr = SecretStr("")
    perfectcorp_base_url: str = "https://yce-api-01.makeupar.com"
    perfectcorp_skin_version: str = "v2.0"
    perfectcorp_concerns: str = "acne,redness,oiliness,moisture,pore,texture,age_spot"
    perfectcorp_timeout_s: int = 60

    image_storage_dir: Path = Path("storage/private_images")
    image_encryption_key: SecretStr = SecretStr("")
    max_image_mb: int = 10

    history_limit: int = 20
    rate_limit_per_minute: int = 20
    max_text_length: int = 2000

    salon_name: str = "Beauty Salon"
    salon_contact: str = ""

    @field_validator("telegram_webhook_secret")
    @classmethod
    def _check_secret(cls, v: SecretStr) -> SecretStr:
        if not _SECRET_RE.match(v.get_secret_value()):
            raise ValueError("TELEGRAM_WEBHOOK_SECRET: 16-256 belgi, faqat A-Z a-z 0-9 _ - bo'lishi kerak")
        return v

    @field_validator("database_url")
    @classmethod
    def _asyncpg_url(cls, v: str) -> str:
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("public_base_url")
    @classmethod
    def _https_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if v and not v.startswith("https://"):
            raise ValueError("PUBLIC_BASE_URL https:// bilan boshlanishi shart (Telegram talabi)")
        return v

    @property
    def perfectcorp_enabled(self) -> bool:
        return bool(self.perfectcorp_api_key.get_secret_value())

    @property
    def perfectcorp_concern_list(self) -> list[str]:
        return [c.strip() for c in self.perfectcorp_concerns.split(",") if c.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def webhook_url(self) -> str:
        return f"{self.public_base_url}/telegram/webhook" if self.public_base_url else ""

    @property
    def max_image_bytes(self) -> int:
        return self.max_image_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
