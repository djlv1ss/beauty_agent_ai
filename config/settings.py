from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Barcha kerakli o'zgaruvchilar (Environment Variables)
    database_url: str
    
    # is_production xatosini yopish uchun (Render'da avtomatik True bo'ladi)
    is_production: bool = False 
    
    # Agar boshqa sozlamalaringiz bo'lsa, shu yerga qo'shing (masalan secret_key: str)
    # secret_key: str 
    
    # .env faylini o'qish uchun
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

# 1. Funksiya (agar biror joyda ishlatilgan bo'lsa qolib turadi)
def get_settings() -> Settings:
    return Settings()

# 2. MANA BU QATOR ENG MUHIMI! 
# 'ImportError: cannot import name settings' xatosini yo'qotadi.
settings = Settings()
