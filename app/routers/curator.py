from __future__ import annotations

import json
import logging
from typing import Optional
import io
import time

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ContentType
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import async_sessionmaker

from ..states import AssignStarostaState, ScheduleEditState, BroadcastState, ImportStudentsState, DocumentUploadState
from ..repositories import list_students, set_user_role, get_schedule, set_schedule, list_group_users, import_students_from_csv, import_students_from_xlsx
from ..keyboards import confirm_kb, students_inline_kb
from ..utils.google_sheets import export_to_sheets
from ..filters.role import RoleFilter

logger = logging.getLogger(__name__)

curator_router = Router(name="curator")
curator_router.message.filter(RoleFilter({"curator"}))
curator_router.callback_query.filter(RoleFilter({"curator"}))


# Assign starosta
@curator_router.message(F.text.in_({"👤 Назначить старосту", "➕ Добавить старосту"}))
async def choose_starosta(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    async with session_maker() as session:
        students = await list_students(session)
    if not students:
        await message.answer("Нет студентов для выбора.")
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=s.full_name, callback_data=f"cur:set_starosta:{s.id}")] for s in students]
    )
    await message.answer("Выберите студента для назначения старостой:", reply_markup=kb)


@curator_router.callback_query(F.data.startswith("cur:set_starosta:"))
async def confirm_starosta(callback: CallbackQuery, state: FSMContext):
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.set_state(AssignStarostaState.confirming)
    await state.update_data(candidate_id=user_id)
    await callback.message.edit_text("Назначить выбранного пользователя старостой?", reply_markup=confirm_kb("cur:conf_yes", "cur:conf_no"))


@curator_router.callback_query(F.data == "cur:conf_no", AssignStarostaState.confirming)
async def cancel_assign(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Отменено.")


@curator_router.callback_query(F.data == "cur:conf_yes", AssignStarostaState.confirming)
async def do_assign(callback: CallbackQuery, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    data = await state.get_data()
    user_id = int(data.get("candidate_id"))
    async with session_maker() as session:
        await set_user_role(session, user_id, "starosta")
        await session.commit()
    logger.info("Curator %s set starosta user_id=%s", callback.from_user.id, user_id)
    await state.clear()
    await callback.message.edit_text("✅ Староста назначен.")


# Schedule edit
@curator_router.message(F.text == "🕒 Изменить расписание")
async def schedule_edit_mode(message: Message, state: FSMContext):
    await state.set_state(ScheduleEditState.choose_mode)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Загрузить файлом", callback_data="sch:mode:file")],
        [InlineKeyboardButton(text="Ввести текстом", callback_data="sch:mode:text")],
    ])
    await message.answer("Как изменить расписание?", reply_markup=kb)


@curator_router.callback_query(F.data == "sch:mode:file", ScheduleEditState.choose_mode)
async def sch_mode_file(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ScheduleEditState.waiting_for_file)
    await callback.message.edit_text("Пришлите файл (.txt) с расписанием")


@curator_router.callback_query(F.data == "sch:mode:text", ScheduleEditState.choose_mode)
async def sch_mode_text(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ScheduleEditState.waiting_for_text)
    await callback.message.edit_text("Отправьте текст расписания")


@curator_router.message(ScheduleEditState.waiting_for_text)
async def sch_receive_text(message: Message, state: FSMContext, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    content = message.text or ""
    async with session_maker() as session:
        await set_schedule(session, content=content, updated_by_id=current_user.id, group_name=current_user.group_name)
        await session.commit()
    logger.info("Curator %s updated schedule (text)", message.from_user.id)
    await message.answer("✅ Расписание обновлено")
    await state.clear()


@curator_router.message(ScheduleEditState.waiting_for_file, F.content_type == ContentType.DOCUMENT)
async def sch_receive_file(message: Message, state: FSMContext, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    file = message.document
    if not file:
        await message.answer("⚠️ Файл не найден")
        return
    file_obj = await message.bot.get_file(file.file_id)
    downloaded = await message.bot.download_file(file_obj.file_path)
    content = downloaded.read().decode("utf-8", errors="ignore")
    async with session_maker() as session:
        await set_schedule(session, content=content, updated_by_id=current_user.id, group_name=current_user.group_name)
        await session.commit()
    logger.info("Curator %s updated schedule (file)", message.from_user.id)
    await message.answer("✅ Расписание обновлено из файла")
    await state.clear()


# Broadcast
@curator_router.message(F.text == "📢 Рассылка")
async def broadcast_choose(message: Message, state: FSMContext):
    await state.set_state(BroadcastState.choose_type)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Текст", callback_data="bc:text"), InlineKeyboardButton(text="Файл", callback_data="bc:file")],
        [InlineKeyboardButton(text="Опрос", callback_data="bc:poll")],
    ])
    await message.answer("Выберите тип рассылки:", reply_markup=kb)


@curator_router.callback_query(F.data == "bc:text", BroadcastState.choose_type)
async def bc_text(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastState.waiting_for_text)
    await callback.message.edit_text("Введите текст рассылки")


@curator_router.callback_query(F.data == "bc:file", BroadcastState.choose_type)
async def bc_file(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastState.waiting_for_file)
    await callback.message.edit_text("Пришлите файл для рассылки")


@curator_router.callback_query(F.data == "bc:poll", BroadcastState.choose_type)
async def bc_poll(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastState.waiting_for_poll)
    await callback.message.edit_text("Отправьте опрос в формате: вопрос;вариант1;вариант2;[вариант3...] (минимум 2 варианта)")


@curator_router.message(BroadcastState.waiting_for_text)
async def bc_do_text(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    text = message.text or ""
    sent, failed = 0, 0
    async with session_maker() as session:
        users = await list_group_users(session, group_name=None)
    for u in users:
        try:
            await message.bot.send_message(u.tg_id, text)
            sent += 1
        except Exception:
            failed += 1
    logger.info("Curator %s broadcast text sent=%s failed=%s", message.from_user.id, sent, failed)
    await message.answer(f"📬 Разослано: {sent}, ошибок: {failed}")
    await state.clear()


@curator_router.message(BroadcastState.waiting_for_file, F.content_type == ContentType.DOCUMENT)
async def bc_do_file(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    file_id = message.document.file_id if message.document else None
    if not file_id:
        await message.answer("⚠️ Файл не найден")
        return
    sent, failed = 0, 0
    async with session_maker() as session:
        users = await list_group_users(session, group_name=None)
    for u in users:
        try:
            await message.bot.send_document(u.tg_id, file_id)
            sent += 1
        except Exception:
            failed += 1
    logger.info("Curator %s broadcast file sent=%s failed=%s", message.from_user.id, sent, failed)
    await message.answer(f"📬 Разослано: {sent}, ошибок: {failed}")
    await state.clear()


@curator_router.message(BroadcastState.waiting_for_poll)
async def bc_do_poll(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    raw = message.text or ""
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    if len(parts) < 3:
        await message.answer("⚠️ Формат: вопрос;вариант1;вариант2;[вариант3...]")
        return
    question, options = parts[0], parts[1:]
    options = options[:10]
    sent, failed = 0, 0
    async with session_maker() as session:
        users = await list_group_users(session, group_name=None)
    for u in users:
        try:
            await message.bot.send_poll(u.tg_id, question=question, options=options, is_anonymous=False)
            sent += 1
        except Exception:
            failed += 1
    logger.info("Curator %s broadcast poll sent=%s failed=%s", message.from_user.id, sent, failed)
    await message.answer(f"📬 Разослано: {sent}, ошибок: {failed}")
    await state.clear()


# Export to Google Sheets
@curator_router.message(F.text == "📤 Экспорт в Sheets")
async def export_sheets(message: Message, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    try:
        await export_to_sheets(session_maker)
        await message.answer("✅ Экспорт завершён")
    except Exception as e:
        logger.exception("Export failed: %s", e)
        await message.answer("⚠️ Не удалось экспортировать. Проверьте конфигурацию.")


# Import students
@curator_router.message(F.text == "👥 Загрузить список группы")
async def import_students_menu(message: Message, state: FSMContext):
    await state.set_state(ImportStudentsState.choose_mode)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="CSV", callback_data="imp:mode:csv"), InlineKeyboardButton(text="Excel", callback_data="imp:mode:xlsx")],
        [InlineKeyboardButton(text="Ручной ввод", callback_data="imp:mode:text")],
    ])
    await message.answer("Выберите способ загрузки:", reply_markup=kb)


@curator_router.callback_query(F.data.startswith("imp:mode:"), ImportStudentsState.choose_mode)
async def import_mode_chosen(callback: CallbackQuery, state: FSMContext):
    mode = callback.data.split(":")[2]  # type: ignore[union-attr]
    if mode == "text":
        await state.set_state(ImportStudentsState.waiting_for_text)
        await callback.message.edit_text("Отправьте список в формате: id;name;group_id (по одному в строке)")
    else:
        await state.set_state(ImportStudentsState.waiting_for_file)
        await state.update_data(file_mode=mode)
        await callback.message.edit_text("Пришлите файл (CSV/Excel)")


@curator_router.message(ImportStudentsState.waiting_for_file, F.content_type == ContentType.DOCUMENT)
async def import_file(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    data = await state.get_data()
    mode = data.get("file_mode", "csv")
    file = message.document
    if not file:
        await message.answer("⚠️ Файл не найден")
        return
    file_obj = await message.bot.get_file(file.file_id)
    downloaded = await message.bot.download_file(file_obj.file_path)
    content = downloaded.read()
    async with session_maker() as session:
        if mode == "xlsx":
            count = await import_students_from_xlsx(session, content)
        else:
            count = await import_students_from_csv(session, content)
        await session.commit()
    await state.clear()
    await message.answer(f"✅ Загружено студентов: {count}")


@curator_router.message(ImportStudentsState.waiting_for_text)
async def import_text(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    lines = (message.text or "").splitlines()
    buf = io.StringIO()
    buf.write("id,name,group_id\n")
    default_group_name = "Unknown Group"  # Default group name
    for i, line in enumerate(lines):
        parts = [p.strip() for p in line.split(";")]
        if len(parts) == 1:  # Only name is provided
            # Generate a simple ID (e.g., using current timestamp + index)
            student_id = f"temp_{int(time.time())}_{i}"
            full_name = parts[0]
            group_name = default_group_name
        elif len(parts) == 2: # id and name are provided, but no group
            student_id = parts[0]
            full_name = parts[1]
            group_name = default_group_name
        elif len(parts) >= 3:
            student_id = parts[0]
            full_name = parts[1]
            group_name = parts[2]
        else:
            continue # Skip empty or malformed lines
        row = [student_id, full_name, group_name]
        buf.write(",".join(row) + "\n")
    async with session_maker() as session:
        count = await import_students_from_csv(session, buf.getvalue().encode("utf-8"))
        await session.commit()
    await state.clear()
    await message.answer(f"✅ Загружено студентов: {count}")


# Choose student before document upload (optional flow)
@curator_router.message(F.text == "/spravka")
async def start_spravka_with_student(message: Message, state: FSMContext, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    async with session_maker() as session:
        students = await list_students(session)
    if not students:
        await message.answer("Список студентов пуст. Сначала загрузите список.")
        return
    pairs = [(s.id, s.full_name) for s in students]
    await state.set_state(DocumentUploadState.choosing_student)
    await state.update_data(student_choices=pairs)
    await message.answer("Выберите студента:", reply_markup=students_inline_kb(pairs, page=0, per_page=10, cb_prefix="spr:stud:"))


@curator_router.callback_query(F.data.startswith("spr:stud:"), DocumentUploadState.choosing_student)
async def pick_student_for_spravka(callback: CallbackQuery, state: FSMContext):
    sid = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(for_student_id=sid)
    await state.set_state(DocumentUploadState.waiting_for_file)
    await callback.message.edit_text("Пришлите файл справки для выбранного студента")
