from __future__ import annotations

from typing import Any, Callable, Dict, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import Update
from sqlalchemy.ext.asyncio import async_sessionmaker

from config import settings
from ..repositories import get_or_create_user, set_user_role


class RoleMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: Dict[str, Any],
    ) -> Any:
        session_maker: async_sessionmaker | None = data.get("session_maker")
        if session_maker is None:
            # If not passed explicitly, skip user binding
            return await handler(event, data)

        tg_user = data.get("event_from_user") or getattr(event, "from_user", None)
        if tg_user is None:
            return await handler(event, data)

        async with session_maker() as session:
            user = await get_or_create_user(session, tg_id=tg_user.id, full_name=getattr(tg_user, "full_name", None))
            if tg_user.id in (settings.curator_ids or []) and user.role != "curator":
                await set_user_role(session, user.id, "curator")
                user.role = "curator"
            await session.commit()
            data["current_user"] = user
        return await handler(event, data)
