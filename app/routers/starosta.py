from __future__ import annotations

from datetime import date, datetime, timedelta
import io
import logging

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func, Integer
from sqlalchemy.ext.asyncio import async_sessionmaker

# Календарь больше не используется в основном сценарии, но импорт оставлен на случай расширения
# from aiogram3_calendar import SimpleCalendar, simple_cal_callback

from ..states import AttendanceState
from ..keyboards import attendance_keyboard, pair_select_kb
from ..models import User, Attendance
from ..repositories import list_group_users, get_attendance_for_day, upsert_attendance_bulk
from ..filters.role import RoleFilter

logger = logging.getLogger(__name__)

starosta_router = Router(name="starosta")
starosta_router.message.filter(RoleFilter({"starosta", "curator"}))
starosta_router.callback_query.filter(RoleFilter({"starosta", "curator"}))


@starosta_router.message(F.text == "✅ Отметить посещаемость")
async def start_attendance_flow(message: Message, state: FSMContext):
    # Новый сценарий: сначала выбор пары; дата — сегодня
    today_str = date.today().isoformat()
    await state.update_data(day=today_str)
    await state.set_state(AttendanceState.choosing_pair)
    await message.answer("Выберите пару:", reply_markup=pair_select_kb())


@starosta_router.callback_query(F.data.startswith("pair:"), AttendanceState.choosing_pair)
async def on_pair_chosen(
    callback: CallbackQuery,
    state: FSMContext,
    current_user,
    session_maker: async_sessionmaker,
):  # type: ignore[no-redef]
    pair = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    data = await state.get_data()
    day_str = data.get("day")
    chosen = date.fromisoformat(day_str)

    async with session_maker() as session:
        users = await list_group_users(session, group_name=current_user.group_name)
        existing = await get_attendance_for_day(session, chosen, group_name=current_user.group_name, pair_number=pair)
    existing_by_student = {a.student_id: a.present for a in existing}

    users_compact = [(u.id, u.full_name) for u in users]
    presence_map = {str(uid): bool(existing_by_student.get(uid, False)) for uid, _ in users_compact}
    await state.update_data(users=users_compact, presence={day_str: presence_map}, pair=pair)

    rows = [(uid, name, presence_map[str(uid)]) for uid, name in users_compact]
    await callback.message.edit_text(
        f"Отметка посещаемости за {chosen.strftime('%d.%m.%Y')} (пара {pair})",
        reply_markup=attendance_keyboard(rows, day_str=day_str, pair=pair),
    )
    await state.set_state(AttendanceState.marking)


@starosta_router.callback_query(F.data.startswith("att:toggle:"), AttendanceState.marking)
async def toggle_presence(callback: CallbackQuery, state: FSMContext):
    # att:toggle:<uid>:<day>:<pair>
    parts = callback.data.split(":")  # type: ignore[union-attr]
    _, _, uid_str, day_str, pair_str = parts
    data = await state.get_data()
    presence = data.get("presence", {})
    day_presence = presence.get(day_str, {})
    current = bool(day_presence.get(uid_str, False))
    day_presence[uid_str] = not current
    presence[day_str] = day_presence
    data["presence"] = presence
    await state.set_data(data)

    users = data.get("users", [])
    rows = [(uid, name, bool(day_presence.get(str(uid), False))) for uid, name in users]
    await callback.message.edit_reply_markup(reply_markup=attendance_keyboard(rows, day_str=day_str, pair=int(pair_str)))
    await callback.answer("Обновлено")


@starosta_router.callback_query(F.data.startswith("att:save:"), AttendanceState.marking)
async def save_presence(
    callback: CallbackQuery,
    state: FSMContext,
    current_user,
    session_maker: async_sessionmaker,
):  # type: ignore[no-redef]
    _, _, day_str, pair_str = callback.data.split(":")  # type: ignore[union-attr]
    pair = int(pair_str)
    data = await state.get_data()
    users = data.get("users", [])
    presence = data.get("presence", {}).get(day_str, {})

    presence_map = {int(uid): bool(presence.get(str(uid), False)) for uid, _ in users}
    day = date.fromisoformat(day_str)

    async with session_maker() as session:
        await upsert_attendance_bulk(session, day=day, marked_by_id=current_user.id, presence_map=presence_map, pair_number=pair)
        await session.commit()
    logger.info("%s saved attendance for %s pair=%s; updated=%s", current_user.id, day_str, pair, len(presence_map))
    await callback.message.edit_text(f"✅ Сохранено за {day.strftime('%d.%m.%Y')} (пара {pair})")
    await state.clear()


@starosta_router.message(F.text == "📊 Статистика")
async def show_stats(message: Message, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    # last 30 days stats
    async with session_maker() as session:
        end = date.today()
        start = end - timedelta(days=30)
        q = (
            select(Attendance.day, func.sum(func.cast(Attendance.present, Integer)))
            .join(User, Attendance.student_id == User.id)
            .where(Attendance.day.between(start, end))
        )
        if current_user.group_name:
            q = q.where(User.group_name == current_user.group_name)
        q = q.group_by(Attendance.day).order_by(Attendance.day.asc())
        rows = await session.execute(q)
        records = list(rows.all())

    import matplotlib.pyplot as plt

    days = [r[0] for r in records]
    values = [int(r[1] or 0) for r in records]
    if not days:
        await message.answer("Нет данных для статистики.")
        return
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.plot(days, values, marker="o")
    ax.set_title("Посещаемость (30 дней)")
    ax.set_ylabel("Присутствовало")
    ax.grid(True)
    import io
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png")
    buf.seek(0)
    await message.answer_photo(photo=buf.getvalue(), caption="Статистика")
    buf.close()
