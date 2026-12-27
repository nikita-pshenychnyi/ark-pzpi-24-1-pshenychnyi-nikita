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
- `tests/test_api.py` — функціональні тести
