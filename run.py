from __future__ import annotations

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.utils.token import validate_token, TokenValidationError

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
    logger = logging.getLogger(__name__)
    logger.info("Starting bot")

    # Проверка BOT_TOKEN
    if not settings.bot_token:
        logger.critical("BOT_TOKEN is not set! Exiting.")
        sys.exit(1)
    try:
        validate_token(settings.bot_token)
    except TokenValidationError:
        masked = settings.bot_token[:6] + "..." if len(settings.bot_token) > 6 else "(too short)"
        logger.critical(
            "BOT_TOKEN format is invalid (got: %s). Ensure it looks like '<digits>:<35-chars>' and is set in environment variables.",
            masked,
        )
        sys.exit(1)

    # Доп. отладочная информация по длине токена (без утечки секрета)
    try:
        token_prefix = settings.bot_token.split(":", 1)[0] if ":" in settings.bot_token else "no_colon"
        logger.info("BOT_TOKEN looks present: prefix=%s, length=%d", token_prefix, len(settings.bot_token))
    except Exception:
        logger.info("BOT_TOKEN present but could not parse prefix")

    try:
        engine, session_maker = create_engine_and_sessionmaker(settings.database_url)
        await init_models(engine)

        try:
            bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        except TokenValidationError:
            masked = settings.bot_token[:6] + "..." if len(settings.bot_token) > 6 else "(too short)"
            logger.critical("BOT_TOKEN failed validation at Bot init (got: %s)", masked)
            sys.exit(1)
        dp = Dispatcher(storage=MemoryStorage())

        # Middlewares
        dp.update.outer_middleware(RoleMiddleware())

        # Routers
        dp.include_router(common_router)
        dp.include_router(student_router)
        dp.include_router(starosta_router)
        dp.include_router(curator_router)

        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), session_maker=session_maker)
    except Exception as e:
        logger.critical(f"Bot failed to start: {e}", exc_info=True)
        raise
    finally:
        try:
            await engine.dispose()
            logger.info("Engine disposed")
        except Exception as e:
            logger.error(f"Error disposing engine: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Bot stopped")
