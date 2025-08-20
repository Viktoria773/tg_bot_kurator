from __future__ import annotations

from dataclasses import dataclass
import os
from typing import List

from dotenv import load_dotenv

load_dotenv()


def _csv_ints(value: str | None) -> List[int]:
    if not value:
        return []
    return [int(x.strip()) for x in value.split(",") if x.strip()]


@dataclass
class Settings:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///db.sqlite3")
    curator_ids: List[int] | None = None
    gspread_service_account_json: str = os.getenv("GSPREAD_SERVICE_ACCOUNT_JSON", "")
    google_sheets_spreadsheet_key: str = os.getenv("GOOGLE_SHEETS_SPREADSHEET_KEY", "")

    def __post_init__(self) -> None:
        self.curator_ids = _csv_ints(os.getenv("CURATOR_IDS"))


settings = Settings()
