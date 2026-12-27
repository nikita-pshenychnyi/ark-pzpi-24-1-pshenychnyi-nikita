"""Entry point of the FieldKit Return server (Web API)."""
from fastapi import FastAPI
from sqlalchemy import event
from sqlalchemy.engine import Engine

from .database import Base, engine
from . import admin, iot, operations
from .routers import crud_routers, kit_modules_router


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, _record):
    """SQLite checks foreign keys only when this pragma is on."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")


def create_app() -> FastAPI:
    application = FastAPI(
        title="FieldKit Return API",
        description="Контроль повернення польових датчиків після експедиції",
        version="0.5.0",
    )
    Base.metadata.create_all(bind=engine)
    application.include_router(kit_modules_router)
    application.include_router(operations.router)
    application.include_router(admin.router)
    application.include_router(iot.router)
    for router in crud_routers:
        application.include_router(router)

    @application.get("/api/health", tags=["service"])
    def health():
        return {"status": "ok", "version": application.version,
                "database": engine.dialect.name}

    return application


app = create_app()
