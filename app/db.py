from __future__ import annotations

from typing import Tuple

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def create_engine_and_sessionmaker(database_url: str) -> Tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(database_url, future=True, pool_pre_ping=True)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_maker


async def _migrate(engine: AsyncEngine) -> None:
    # SQLite lightweight migration: add pair_number if missing
    async with engine.begin() as conn:
        res = await conn.exec_driver_sql("PRAGMA table_info(attendance)")
        cols = [row[1] for row in res.fetchall()] if res else []
        if "pair_number" not in cols:
            await conn.exec_driver_sql("ALTER TABLE attendance ADD COLUMN pair_number INTEGER DEFAULT 1")


async def init_models(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _migrate(engine)
