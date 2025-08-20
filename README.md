## Telegram Bot (aiogram 3.x)

### Quickstart
1. Create and fill `.env`:
   - `BOT_TOKEN=...`
   - `DATABASE_URL=sqlite+aiosqlite:///db.sqlite3`
   - `CURATOR_IDS=123456789,987654321`
   - `GSPREAD_SERVICE_ACCOUNT_JSON=service_account.json`
   - `GOOGLE_SHEETS_SPREADSHEET_KEY=...`
2. Install deps:
```bash
pip install -r requirements.txt
```
3. Run locally (long polling):
```bash
python run.py
```

### Deploy (VPS)
- Use Python 3.11+, venv, set env vars, run `python run.py` under a process manager.

### Deploy (Heroku)
- Commit repo, set env vars, scale worker:
```bash
heroku ps:scale worker=1
```

### Roles
- student: отправка справок, просмотр расписания
- starosta: отметка посещаемости, статистика
- curator: назначение старосты, изменение расписания, рассылка, экспорт

### Structure
- `config.py` – конфигурация
- `app/db.py` – Async engine/session
- `app/models.py` – таблицы
- `app/repositories.py` – DAO
- `app/keyboards.py` – клавиатуры
- `app/states.py` – FSM
- `app/middlewares/role.py` – роль пользователя
- `app/routers/` – обработчики
- `app/utils/google_sheets.py` – экспорт в Google Sheets

### Notes
- БД создаётся автоматически на старте.
- Логи в `bot.log`.
