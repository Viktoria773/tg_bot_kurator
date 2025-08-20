## Описание проекта и инструкция по работе с ботом (aiogram 3.x)

### Обзор
Это Telegram-бот для учебной группы на базе aiogram 3.x.
Поддерживает роли, отметку посещаемости, статистику, загрузку справок, редактирование расписания, рассылки и экспорт в Google Sheets.

### Структура проекта
- `run.py` — точка входа (инициализация бота, роутеров, мидлварей, запуск long polling)
- `config.py` — конфигурация из переменных окружения (`.env`)
- `requirements.txt` — зависимости
- `Procfile`, `runtime.txt` — деплой на Heroku
- `app/` — приложение
  - `db.py` — SQLAlchemy Async engine/session и `init_models`
  - `models.py` — модели БД: `User`, `Attendance`, `Document`, `Schedule`
  - `repositories.py` — DAO/репозитории для оптимизированного доступа к БД
  - `keyboards.py` — клавиатуры (главное меню, подтверждения, посещаемость)
  - `states.py` — FSM-состояния (загрузка справки, расписание, рассылка, посещаемость)
  - `middlewares/role.py` — мидлварь ролей (подтягивает пользователя из БД, назначает куратора)
  - `filters/role.py` — фильтр по ролям
  - `routers/` — роутеры
    - `common.py` — /start и показ главного меню (адаптивно по роли)
    - `student.py` — действия студента (справки, расписание)
    - `starosta.py` — действия старосты (посещаемость, статистика)
    - `curator.py` — действия куратора (староста, расписание, рассылка, экспорт)
  - `utils/google_sheets.py` — экспорт данных в Google Sheets
  - `logger.py` — настройка логирования (консоль + файл `bot.log`)

### Роли и права
- `student` (студент):
  - Отправка справки (файл + описание)
  - Просмотр расписания
- `starosta` (староста):
  - Отметка посещаемости группы по датам (inline-календарь)
  - Просмотр статистики посещаемости (график за 30 дней)
- `curator` (куратор):
  - Назначение/добавление старосты (с подтверждением)
  - Изменение расписания (файл/текст)
  - Рассылка (текст/файл/опрос)
  - Экспорт данных в Google Sheets

Роль куратора автоматически назначается пользователям, чьи Telegram ID указаны в `CURATOR_IDS` (через запятую).

### Главное меню и действия
- Студент:
  - `📤 Отправить справку` — FSM: документ → описание → сохранение в БД
  - `🗓 Расписание` — вывод актуального расписания из таблицы `schedule`
- Староста:
  - `✅ Отметить посещаемость` — выбор даты через inline-календарь (пакет `aiogram3-calendar`), затем список студентов с кнопками `✅/❌` и сохранение отметок
  - `📊 Статистика` — отправка графика посещаемости за 30 дней
- Куратор:
  - `👤 Назначить старосту` / `➕ Добавить старосту` — выбор студента из списка с подтверждением
  - `🕒 Изменить расписание` — выбрать режим (файл/текст) и обновить `schedule`
  - `📢 Рассылка` — выбрать тип (текст/файл/опрос) и разослать всем пользователям
  - `📤 Экспорт в Sheets` — выгрузка `users` и `attendance` в Google Sheets

### FSM-сценарии
- `DocumentUploadState`: загрузка справки (документ → описание)
- `ScheduleEditState`: выбор режима (файл/текст) → получение содержимого → сохранение
- `BroadcastState`: выбор типа рассылки (текст/файл/опрос) → содержание → рассылка
- `AttendanceState`: выбор даты (календарь) → отметка присутствия → сохранение

### База данных
Используется SQLAlchemy 2.x (async) + SQLite/aiosqlite по умолчанию.
Модели:
- `User`: `id`, `tg_id` (unique), `full_name`, `role` (`student|starosta|curator`), `group_name`, `created_at`
- `Attendance`: `id`, `day`, `present`, `student_id`, `marked_by_id`, `created_at`
  - Уникальность: (`student_id`, `day`)
- `Document`: `id`, `user_id`, `file_id`, `doc_type`, `description`, `uploaded_at`
- `Schedule`: `id`, `group_name`, `content`, `updated_by_id`, `updated_at`

Создание схемы происходит автоматически на старте (см. `init_models`).

### Переменные окружения (`.env`)
Пример `.env` (в корне проекта, рядом с `run.py`):
```env
BOT_TOKEN=123456:ABC-YourTelegramBotToken
DATABASE_URL=sqlite+aiosqlite:///db.sqlite3
CURATOR_IDS=111111111,222222222
GSPREAD_SERVICE_ACCOUNT_JSON=service_account.json
GOOGLE_SHEETS_SPREADSHEET_KEY=your_spreadsheet_key
```
- `BOT_TOKEN` — токен бота от BotFather
- `DATABASE_URL` — строка подключения (SQLite, либо PostgreSQL `postgresql+asyncpg://user:pass@host:5432/db`)
- `CURATOR_IDS` — Telegram ID кураторов (через запятую)
- `GSPREAD_SERVICE_ACCOUNT_JSON` — путь к JSON ключу сервисного аккаунта Google
- `GOOGLE_SHEETS_SPREADSHEET_KEY` — ключ таблицы (между `/d/` и `/edit` в URL)

### Настройка Google Sheets
1) Создать проект в Google Cloud → включить Google Sheets API и Google Drive API
2) Создать Service Account → сгенерировать ключ (JSON) → сохранить как `service_account.json`
3) Открыть JSON, взять `client_email`
4) Расшарить нужную таблицу Google на `client_email` (права «Редактор»)
5) Положить `service_account.json` в корень проекта и указать путь в `.env`

### Установка и запуск (локально)
1) Установить Python 3.11+
2) Создать и активировать виртуальное окружение:
```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force
.\.venv\Scripts\Activate.ps1
```
3) Установка зависимостей:
```powershell
pip install --upgrade pip
pip install -r requirements.txt
```
4) Запуск бота:
```powershell
python run.py
```

### Деплой (VPS)
- Установить Python 3.11+, создать venv, установить зависимости, задать переменные окружения, запустить `python run.py` под `systemd`/`pm2`/`supervisor`.

### Деплой (Heroku)
- Задать env vars, добавить Procfile/runtime.txt (уже есть), запустить воркер:
```bash
heroku ps:scale worker=1
```
- Если нельзя хранить `service_account.json` в репозитории, используйте переменную `GSPREAD_JSON` и создавайте файл на лету в Procfile:
```bash
worker: sh -c "printf \"$GSPREAD_JSON\" > service_account.json && python run.py"
```

### Экспорт в Google Sheets
- Кнопка `📤 Экспорт в Sheets` (доступна куратору) выгружает:
  - Лист `Users`: id, tg_id, full_name, role, group_name, created_at
  - Лист `Attendance`: id, day, present, student_id, marked_by_id, created_at

### Логирование
- Логи пишутся в консоль и в файл `bot.log` (ротация). Логируются действия куратора и старосты (назначение, обновления, сохранения посещаемости, рассылки и т.д.).

### Частые проблемы
- `FileNotFoundError` по ключу: неверный путь в `GSPREAD_SERVICE_ACCOUNT_JSON`
- `403/insufficientPermissions`: таблица не расшарена на `client_email` сервисного аккаунта
- `SpreadsheetNotFound`: неверный `GOOGLE_SHEETS_SPREADSHEET_KEY` или нет доступа
- `BOT_TOKEN` пустой: не задан в `.env`/окружении

### Советы по эксплуатации
- Не коммить `service_account.json` в публичные репозитории; добавьте в `.gitignore`
- Для PostgreSQL используйте `postgresql+asyncpg://...` (надёжнее на проде)
- Добавляйте свой Telegram ID в `CURATOR_IDS` для доступа к функциям куратора
- Для больших групп при рассылках делайте паузы/ограничения, если будет слишком много ошибок от Telegram API

### Контрольный список запуска
- `.env` создан, значения заполнены
- `service_account.json` на месте, таблица расшарена на `client_email`
- зависимости установлены: `pip install -r requirements.txt`
- запущен бот: `python run.py` → в Telegram отправьте `/start`
