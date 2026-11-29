from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from config.settings import settings
from database.session import get_session_factory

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


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

