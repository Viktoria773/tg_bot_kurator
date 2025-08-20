from __future__ import annotations

from typing import Iterable, Optional

from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


def main_menu(role: str, has_starosta: bool = True) -> ReplyKeyboardMarkup:
    buttons: list[list[KeyboardButton]] = []
    # base actions per role
    if role == "student":
        buttons.append([KeyboardButton(text="📤 Отправить справку"), KeyboardButton(text="🗓 Расписание")])
    else:
        buttons.append([KeyboardButton(text="🗓 Расписание")])

    if role in {"starosta", "curator"}:
        buttons.append([KeyboardButton(text="✅ Отметить посещаемость"), KeyboardButton(text="📊 Статистика")])

    if role == "curator":
        row: list[KeyboardButton] = [KeyboardButton(text="👤 Назначить старосту"), KeyboardButton(text="🕒 Изменить расписание")]
        # кнопка «➕ Добавить старосту» удалена по требованию
        buttons.append(row)
        buttons.append([KeyboardButton(text="📢 Рассылка"), KeyboardButton(text="📤 Экспорт в Sheets")])
        buttons.append([KeyboardButton(text="👥 Загрузить список группы")])

    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def confirm_kb(yes_cb: str, no_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да", callback_data=yes_cb), InlineKeyboardButton(text="❌ Нет", callback_data=no_cb)]
    ])


def attendance_keyboard(users: list[tuple[int, str, bool]], day_str: str, pair: int | None = None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for uid, name, present in users:
        status = "✅" if present else "❌"
        rows.append([
            InlineKeyboardButton(text=f"{status} {name}", callback_data=f"att:toggle:{uid}:{day_str}:{pair or 1}")
        ])
    rows.append([InlineKeyboardButton(text="💾 Сохранить", callback_data=f"att:save:{day_str}:{pair or 1}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pair_select_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 пара", callback_data="pair:1"), InlineKeyboardButton(text="2 пара", callback_data="pair:2"), InlineKeyboardButton(text="3 пара", callback_data="pair:3")]
    ])


def students_inline_kb(students: list[tuple[int, str]], page: int = 0, per_page: int = 10, cb_prefix: str = "stud:pick:") -> InlineKeyboardMarkup:
    start = page * per_page
    chunk = students[start:start + per_page]
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for idx, (sid, name) in enumerate(chunk, start=1):
        row.append(InlineKeyboardButton(text=name, callback_data=f"{cb_prefix}{sid}"))
        if idx % 5 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"stud:page:{page-1}"))
    if start + per_page < len(students):
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"stud:page:{page+1}"))
    if nav:
        rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)
