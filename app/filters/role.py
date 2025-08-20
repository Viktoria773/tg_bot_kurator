from __future__ import annotations

from typing import Any, Iterable

from aiogram.filters import BaseFilter
from aiogram.types import Update


class RoleFilter(BaseFilter):
    def __init__(self, allowed_roles: Iterable[str]):
        self.allowed = set(allowed_roles)

    async def __call__(self, update: Update, current_user: Any | None = None) -> bool:  # type: ignore[override]
        if current_user is None:
            return False
        return current_user.role in self.allowed
