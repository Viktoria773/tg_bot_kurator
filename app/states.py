from __future__ import annotations

from aiogram.fsm.state import StatesGroup, State


class DocumentUploadState(StatesGroup):
    waiting_for_file = State()
    waiting_for_description = State()
    choosing_student = State()


class ScheduleEditState(StatesGroup):
    choose_mode = State()  # file or text
    waiting_for_file = State()
    waiting_for_text = State()


class BroadcastState(StatesGroup):
    choose_type = State()  # text/file/poll
    waiting_for_text = State()
    waiting_for_file = State()
    waiting_for_poll = State()


class AssignStarostaState(StatesGroup):
    choosing_student = State()
    confirming = State()


class AttendanceState(StatesGroup):
    choosing_day = State()
    choosing_pair = State()
    marking = State()


class ImportStudentsState(StatesGroup):
    choose_mode = State()  # file/text
    waiting_for_file = State()
    waiting_for_text = State()
