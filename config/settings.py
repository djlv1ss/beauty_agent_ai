import os
from dotenv import load_dotenv
from functools import lru_cache

load_dotenv()


class Settings:
    database_url: str = os.getenv("DATABASE_URL", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")


settings = Settings()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
