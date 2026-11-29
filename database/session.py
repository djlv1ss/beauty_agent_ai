from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from config.settings import settings


class Base(DeclarativeBase):
    pass


# Neon DATABASE_URL ichidagi sslmode parametrini olib tashlaymiz
database_url = settings.database_url

if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+asyncpg://",
        1
    )

# sslmode asyncpg tomonidan qabul qilinmaydi
if "sslmode=" in database_url:
    parts = database_url.split("?", 1)
    database_url = parts[0]

engine = create_async_engine(
    database_url,
    connect_args={
        "ssl": "require"
    },
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# ==========================================
# 1. get_session_factory (Oldingi xatoni tuzatish uchun)
# ==========================================
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return AsyncSessionLocal


# ==========================================
# 2. init_db (Yangi xatoni tuzatish uchun - factory.py chaqiradi)
# ==========================================
async def init_db():
    """
    Dastur ishga tushganda ma'lumotlar bazasi bilan ulanishni tekshiradi 
    va jadvallarni yaratadi (agar yaratilmagan bo'lsa).
    """
    async with engine.begin() as conn:
        # models.py dagi barcha jadvallarni yaratish
        # DIQQAT: bu yerda barcha modellaringiz import qilingan bo'lishi kerak, 
        # aks holda ular jadvalga aylanmaydi. Masalan: import app.models
        await conn.run_sync(Base.metadata.create_all)


# ==========================================
# 3. dispose_engine (Yangi xatoni tuzatish uchun - factory.py chaqiradi)
# ==========================================
async def dispose_engine():
    """
    Dastur to'xtaganda (shutdown) bazaga ulanishlarni yopadi.
    """
    await engine.dispose()
