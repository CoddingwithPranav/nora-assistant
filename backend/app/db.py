"""Async SQLAlchemy engine and session plumbing."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a request-scoped session."""
    async with SessionLocal() as session:
        yield session


async def init_models() -> None:
    """Create tables if they do not exist.

    Deliberately no Alembic yet -- the schema is small and still moving. Add
    migrations once it settles.
    """
    from app import models  # noqa: F401  (register mappers before create_all)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
