# FieldKit Return — серверна частина

Програмна система для контролю повернення польових датчиків після експедиції.
Стек: Python 3.12, FastAPI, SQLAlchemy 2 (ORM), SQLite.

## Запуск (Windows)

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Документація API (Swagger UI): http://127.0.0.1:8000/docs

## Перевірка

```
.venv\Scripts\python -m pytest -v
```

## Структура

- `app/database.py` — підключення до БД, сесії
- `app/models.py` — ORM-моделі (таблиці БД)
- `app/schemas.py` — формати запитів і відповідей API
- `app/crud.py` — функції роботи з БД (CRUD)
- `app/routers.py` — REST-ендпоінти
- `app/main.py` — точка входу
- `app/services/inventory.py` — бізнес-логіка видачі та перевірки повернення (ЛР3)
- `app/services/analytics.py` — математична обробка даних (ЛР3)
- `app/services/settings.py`, `app/services/backup.py` — налаштування, експорт/імпорт, резервні копії (ЛР3)
- `app/i18n.py` — локалізація uk/en, одиниці вимірювання, часові пояси (ЛР3)
- `app/operations.py`, `app/admin.py` — API бізнес-логіки та адміністрування (ЛР3)
- `tests/` — функціональні тести (22)

## Адміністрування

Запити `/api/admin/...` потребують заголовка `X-Admin-Token`. Значення задається змінною
середовища `FIELDKIT_ADMIN_TOKEN` (для розробки за замовчуванням `admin-dev-token`).
