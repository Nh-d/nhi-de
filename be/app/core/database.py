import asyncio
from collections.abc import AsyncGenerator, Coroutine
from contextlib import asynccontextmanager
from typing import Annotated, Any, TypeVar

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

T = TypeVar("T")
settings = get_settings()


def build_async_engine(pool_size: int, max_overflow: int) -> AsyncEngine:
    """Create a pooled SQLAlchemy asyncpg engine."""
    return create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
        future=True,
    )


async_engine = build_async_engine(
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
)
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Persistent loop & pooled async engine per Celery worker process
_worker_loop: asyncio.AbstractEventLoop | None = None
_worker_engine: AsyncEngine | None = None
_worker_session_maker: async_sessionmaker[AsyncSession] | None = None


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Yield an async SQLAlchemy session per FastAPI request."""
    async with AsyncSessionLocal() as session:
        yield session


def run_in_worker_loop(coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine on a persistent worker event loop so DB pooling is reused."""
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
    return _worker_loop.run_until_complete(coro)


@asynccontextmanager
async def worker_async_session() -> AsyncGenerator[AsyncSession]:
    """Yield a pooled async session bound to the Celery worker's persistent event loop."""
    global _worker_engine, _worker_session_maker
    if _worker_engine is None:
        _worker_engine = build_async_engine(
            pool_size=settings.DB_WORKER_POOL_SIZE,
            max_overflow=settings.DB_WORKER_MAX_OVERFLOW,
        )
        _worker_session_maker = async_sessionmaker(
            bind=_worker_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    assert _worker_session_maker is not None
    async with _worker_session_maker() as session:
        yield session


async def dispose_worker_engine() -> None:
    """Dispose the Celery worker async connection pool cleanly."""
    global _worker_engine, _worker_session_maker
    if _worker_engine is not None:
        await _worker_engine.dispose()
        _worker_engine = None
        _worker_session_maker = None


SessionDep = Annotated[AsyncSession, Depends(get_db)]
