from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # ... sizning mavjud sozlamalaringiz (database_url, secret_key va h.k.) ...
    database_url: str
    
    # MANA SHU QATORNI QO'SHING:
    is_production: bool = False  # Standart qiymat False (lokal uchun)
    
    # Agar .env faylini o'qiydigan bo'lsangiz:
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

def get_settings() -> Settings:
    return Settings()
