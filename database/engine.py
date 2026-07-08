from sqlalchemy.ext.asyncio import (
    AsyncSession, AsyncEngine,
    create_async_engine, async_sessionmaker
)
from sqlalchemy.orm import declarative_base

from config import settings

Base = declarative_base()

# Railway da DATABASE_URL = postgresql://... bo'lishi mumkin
# SQLAlchemy async uchun postgresql+asyncpg:// kerak
def _fix_url(url: str) -> str:
    """Railway bergan postgres:// → postgresql+asyncpg:// ga o'zgartirish"""
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


_db_url = _fix_url(settings.DATABASE_URL)

# SQLite va PostgreSQL uchun farqli sozlamalar
_connect_args = {}
if _db_url.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

engine: AsyncEngine = create_async_engine(
    _db_url,
    echo=False,
    future=True,
    connect_args=_connect_args,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_session() -> AsyncSession:
    async with async_session_maker() as session:
        yield session


async def init_db() -> None:
    """Barcha jadvallarni yaratish (agar mavjud bo'lmasa)."""
    from .models import Base as ModelsBase
    async with engine.begin() as conn:
        await conn.run_sync(ModelsBase.metadata.create_all)
