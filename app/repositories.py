from __future__ import annotations

from datetime import date
from typing import Iterable, Optional
import io
import csv

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .models import User, Attendance, Document, Schedule

# --- simple in-memory cache for students by group ---
_students_cache: dict[tuple[Optional[str]], list[User]] = {}


def invalidate_students_cache() -> None:
    _students_cache.clear()


# Users
async def get_or_create_user(session: AsyncSession, tg_id: int, full_name: str | None = None) -> User:
    result = await session.execute(select(User).where(User.tg_id == tg_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(tg_id=tg_id, full_name=full_name or str(tg_id), role="student")
        session.add(user)
        await session.flush()
        invalidate_students_cache()
    return user


async def set_user_role(session: AsyncSession, user_id: int, role: str) -> None:
    await session.execute(update(User).where(User.id == user_id).values(role=role))
    invalidate_students_cache()


async def list_students(session: AsyncSession, group_name: Optional[str] = None) -> list[User]:
    cache_key = (group_name,)
    cached = _students_cache.get(cache_key)
    if cached is not None:
        return cached
    stmt = select(User).where(User.role == "student").order_by(User.full_name.asc())
    if group_name:
        stmt = stmt.where(User.group_name == group_name)
    rows = await session.execute(stmt)
    result = list(rows.scalars().all())
    _students_cache[cache_key] = result
    return result


async def list_group_users(session: AsyncSession, group_name: Optional[str]) -> list[User]:
    stmt = select(User).order_by(User.full_name.asc())
    if group_name:
        stmt = stmt.where(User.group_name == group_name)
    rows = await session.execute(stmt)
    return list(rows.scalars().all())


async def list_starostas(session: AsyncSession, group_name: Optional[str] = None) -> list[User]:
    stmt = select(User).where(User.role == "starosta")
    if group_name:
        stmt = stmt.where(User.group_name == group_name)
    rows = await session.execute(stmt)
    return list(rows.scalars().all())


async def has_starosta(session: AsyncSession, group_name: Optional[str] = None) -> bool:
    return len(await list_starostas(session, group_name)) > 0


async def find_user_by_tg(session: AsyncSession, tg_id: int) -> Optional[User]:
    rows = await session.execute(select(User).where(User.tg_id == tg_id))
    return rows.scalar_one_or_none()


# Attendance
async def get_attendance_for_day(
    session: AsyncSession,
    day: date,
    group_name: Optional[str],
    pair_number: Optional[int] = None,
) -> list[Attendance]:
    from sqlalchemy import select
    from .models import User as MUser

    stmt = (
        select(Attendance)
        .join(MUser, Attendance.student_id == MUser.id)
        .where(Attendance.day == day)
        .order_by(MUser.full_name.asc())
    )
    if pair_number is not None:
        stmt = stmt.where(Attendance.pair_number == pair_number)
    if group_name:
        stmt = stmt.where(MUser.group_name == group_name)
    rows = await session.execute(stmt)
    return list(rows.scalars().all())


async def upsert_attendance_bulk(
    session: AsyncSession,
    day: date,
    marked_by_id: int,
    presence_map: dict[int, bool],
    pair_number: int,
) -> None:
    existing = await get_attendance_for_day(session, day, group_name=None, pair_number=pair_number)
    existing_by_student = {a.student_id: a for a in existing}
    for student_id, present in presence_map.items():
        found = existing_by_student.get(student_id)
        if found:
            found.present = present
            found.marked_by_id = marked_by_id
            found.pair_number = pair_number
        else:
            session.add(
                Attendance(
                    day=day,
                    present=present,
                    student_id=student_id,
                    marked_by_id=marked_by_id,
                    pair_number=pair_number,
                )
            )


# Documents
async def add_document(
    session: AsyncSession,
    user_id: int,
    file_id: str,
    doc_type: str = "spravka",
    description: str | None = None,
) -> Document:
    doc = Document(user_id=user_id, file_id=file_id, doc_type=doc_type, description=description)
    session.add(doc)
    await session.flush()
    return doc


# Schedule
async def get_schedule(session: AsyncSession, group_name: Optional[str]) -> Optional[Schedule]:
    stmt = select(Schedule)
    if group_name:
        stmt = stmt.where(Schedule.group_name == group_name)
    stmt = stmt.order_by(Schedule.updated_at.desc())
    rows = await session.execute(stmt)
    return rows.scalars().first()


async def set_schedule(session: AsyncSession, content: str, updated_by_id: Optional[int], group_name: Optional[str]) -> Schedule:
    old = await get_schedule(session, group_name)
    if old:
        old.content = content
        old.updated_by_id = updated_by_id
        return old
    sch = Schedule(content=content, updated_by_id=updated_by_id, group_name=group_name)
    session.add(sch)
    await session.flush()
    return sch


# Import students
async def import_students_from_csv(session: AsyncSession, content: bytes) -> int:
    reader = csv.DictReader(io.StringIO(content.decode("utf-8", errors="ignore")))
    count = 0
    for row in reader:
        try:
            tg_id = int(row.get("id") or row.get("tg_id"))
        except Exception:
            continue
        name = row.get("name") or row.get("full_name") or str(tg_id)
        group_id = row.get("group_id") or row.get("group") or None
        user = await get_or_create_user(session, tg_id=tg_id, full_name=name)
        user.full_name = name
        user.role = "student"
        user.group_name = str(group_id) if group_id else user.group_name
        count += 1
    invalidate_students_cache()
    return count


async def import_students_from_xlsx(session: AsyncSession, content: bytes) -> int:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(content))
    ws = wb.active
    headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
    idx = {h: i for i, h in enumerate(headers)}
    count = 0
    for r in ws.iter_rows(min_row=2):
        def get(h: str) -> Optional[str]:
            j = idx.get(h)
            return str(r[j].value).strip() if j is not None and r[j].value is not None else None
        tg_id_s = get("id") or get("tg_id")
        if not tg_id_s:
            continue
        try:
            tg_id = int(tg_id_s)
        except Exception:
            continue
        name = get("name") or get("full_name") or str(tg_id)
        group_id = get("group_id") or get("group")
        user = await get_or_create_user(session, tg_id=tg_id, full_name=name)
        user.full_name = name
        user.role = "student"
        user.group_name = str(group_id) if group_id else user.group_name
        count += 1
    invalidate_students_cache()
    return count
