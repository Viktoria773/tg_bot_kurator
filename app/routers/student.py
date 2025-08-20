from __future__ import annotations

from aiogram import Router, F
from aiogram.types import Message, ContentType
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import async_sessionmaker

from ..states import DocumentUploadState
from ..repositories import add_document, get_schedule

student_router = Router(name="student")


@student_router.message(F.text == "📤 Отправить справку")
async def start_doc_upload(message: Message, state: FSMContext):
    await state.set_state(DocumentUploadState.waiting_for_file)
    await message.answer("Пришлите файл справки в виде документа (PDF/JPG/PNG)")


@student_router.message(DocumentUploadState.waiting_for_file)
async def on_doc_file(
    message: Message,
    state: FSMContext,
    current_user,
    session_maker: async_sessionmaker,
):  # type: ignore[no-redef]
    if message.content_type != ContentType.DOCUMENT or not message.document:
        await message.answer("⚠️ Пожалуйста, пришлите файл как документ.")
        return
    file_id = message.document.file_id
    await state.update_data(file_id=file_id)
    await state.set_state(DocumentUploadState.waiting_for_description)
    await message.answer("Добавьте описание (или пришлите '-' чтобы пропустить)")


@student_router.message(DocumentUploadState.waiting_for_description)
async def on_doc_description(
    message: Message,
    state: FSMContext,
    current_user,
    session_maker: async_sessionmaker,
):  # type: ignore[no-redef]
    data = await state.get_data()
    file_id = data.get("file_id")
    if not file_id:
        await message.answer("⚠️ Справка не загружена. Начните заново: '📤 Отправить справку'")
        await state.clear()
        return
    description = None if message.text == "-" else (message.text or None)
    # Allow curator to pick student earlier via /spravka
    target_user_id = data.get("for_student_id", current_user.id)
    async with session_maker() as session:
        await add_document(session, user_id=target_user_id, file_id=file_id, description=description)
        await session.commit()
    await message.answer("✅ Справка отправлена!")
    await state.clear()


@student_router.message(F.text == "🗓 Расписание")
async def on_schedule(message: Message, current_user, session_maker: async_sessionmaker):  # type: ignore[no-redef]
    async with session_maker() as session:
        sch = await get_schedule(session, group_name=current_user.group_name)
    if not sch:
        await message.answer("Пока нет расписания.")
        return
    await message.answer(f"<b>Расписание</b>:\n{sch.content}")
