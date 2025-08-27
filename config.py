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


def _clean_env_str(value: str | None) -> str:
    if value is None:
        return ""
    cleaned = value.strip()
    # remove surrounding quotes if present
    if (cleaned.startswith('"') and cleaned.endswith('"')) or (
        cleaned.startswith("'") and cleaned.endswith("'")
    ):
        cleaned = cleaned[1:-1].strip()
    return cleaned


@dataclass
class Settings:
    bot_token: str = _clean_env_str(os.getenv("BOT_TOKEN", ""))
    database_url: str = _clean_env_str(os.getenv("DATABASE_URL", "sqlite+aiosqlite:///db.sqlite3"))
    curator_ids: List[int] | None = None
    gspread_service_account_json: str = _clean_env_str(os.getenv("GSPREAD_SERVICE_ACCOUNT_JSON", ""))
    google_sheets_spreadsheet_key: str = _clean_env_str(os.getenv("GOOGLE_SHEETS_SPREADSHEET_KEY", ""))

    def __post_init__(self) -> None:
        # fallbacks for token naming differences and additional cleanup
        if not self.bot_token:
            self.bot_token = _clean_env_str(
                os.getenv("TELEGRAM_TOKEN", os.getenv("BOT_API_TOKEN", os.getenv("TOKEN", "")))
            )
        self.curator_ids = _csv_ints(os.getenv("CURATOR_IDS"))


settings = Settings()
