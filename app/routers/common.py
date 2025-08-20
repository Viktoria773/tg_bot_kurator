from __future__ import annotations

import asyncio

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import async_sessionmaker

from ..keyboards import main_menu
from ..repositories import has_starosta

common_router = Router(name="common")


@common_router.message(CommandStart())
async def cmd_start(message: Message, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    has_st = True
    if current_user.role == "curator":
        async with session_maker() as session:
            has_st = await has_starosta(session, group_name=current_user.group_name)
    await message.answer(
        text=(
            "👋 Добро пожаловать!\n"
            "Ваша роль: <b>%s</b>. Выберите действие в меню." % current_user.role
        ),
        reply_markup=main_menu(role=current_user.role, has_starosta=has_st),
    )


@common_router.message(F.text.in_({"Меню", "/menu"}))
async def show_menu(message: Message, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    has_st = True
    if current_user.role == "curator":
        async with session_maker() as session:
            has_st = await has_starosta(session, group_name=current_user.group_name)
    await message.answer("Главное меню:", reply_markup=main_menu(role=current_user.role, has_starosta=has_st))
