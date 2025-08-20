from __future__ import annotations

import gspread
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from config import settings
from ..models import User, Attendance


async def export_to_sheets(session_maker: async_sessionmaker) -> None:
    gc = gspread.service_account(filename=settings.gspread_service_account_json)
    sh = gc.open_by_key(settings.google_sheets_spreadsheet_key)

    async with session_maker() as session:
        users_rows = await session.execute(select(User).order_by(User.id.asc()))
        users = list(users_rows.scalars().all())
        att_rows = await session.execute(select(Attendance).order_by(Attendance.day.asc()))
        att = list(att_rows.scalars().all())

    # Users sheet
    ws_users = sh.worksheet("Users") if "Users" in [w.title for w in sh.worksheets()] else sh.add_worksheet(title="Users", rows=1000, cols=10)
    users_data = [["id", "tg_id", "full_name", "role", "group_name", "created_at"]] + [
        [u.id, u.tg_id, u.full_name, u.role, u.group_name or "", u.created_at.isoformat()] for u in users
    ]
    ws_users.clear()
    ws_users.update("A1", users_data)

    # Attendance sheet
    ws_att = sh.worksheet("Attendance") if "Attendance" in [w.title for w in sh.worksheets()] else sh.add_worksheet(title="Attendance", rows=2000, cols=10)
    att_data = [["id", "day", "present", "student_id", "marked_by_id", "created_at"]] + [
        [a.id, a.day.isoformat(), int(a.present), a.student_id, a.marked_by_id or "", a.created_at.isoformat()] for a in att
    ]
    ws_att.clear()
    ws_att.update("A1", att_data)
