from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import settings
from app.db import create_engine_and_sessionmaker, init_models
from app.logger import setup_logging
from app.routers.common import common_router
from app.routers.student import student_router
from app.routers.starosta import starosta_router
from app.routers.curator import curator_router
from app.middlewares.role import RoleMiddleware


async def main() -> None:
    setup_logging()
    logging.getLogger(__name__).info("Starting bot")

    engine, session_maker = create_engine_and_sessionmaker(settings.database_url)
    await init_models(engine)

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())

    # Middlewares
    dp.update.outer_middleware(RoleMiddleware())

    # Routers
    dp.include_router(common_router)
    dp.include_router(student_router)
    dp.include_router(starosta_router)
    dp.include_router(curator_router)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), session_maker=session_maker)
    finally:
        await engine.dispose()
        logging.getLogger(__name__).info("Engine disposed")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Bot stopped")
