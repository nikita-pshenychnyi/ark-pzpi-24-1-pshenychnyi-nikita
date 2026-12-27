"""Administration of data: export, import, backup copies and restore (JSON format)."""
import json
import os
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Date, DateTime, delete, select, text
from sqlalchemy.orm import Session

from ..models import (Checkout, Discrepancy, Expedition, Kit, Module, SensorReading,
                      Setting, User, utc_now)

FORMAT_VERSION = 1
BACKUP_DIR = Path(os.getenv("FIELDKIT_BACKUP_DIR", "./backups"))
# Parent tables first: this order keeps foreign keys valid during import.
TABLES = [Setting, User, Expedition, Kit, Module, Checkout, Discrepancy, SensorReading]


class BackupError(Exception):
    """Raised for a wrong backup name or an incompatible export file."""


def export_data(db: Session) -> dict:
    """All data and settings of the system as one JSON-compatible document."""
    return {
        "format_version": FORMAT_VERSION,
        "exported_at": utc_now().isoformat(),
        "tables": {model.__tablename__: [row_to_dict(row) for row in db.scalars(select(model))]
                   for model in TABLES},
    }


def import_data(db: Session, document: dict) -> dict[str, int]:
    """Replace all data with the content of an export document (one transaction)."""
    if document.get("format_version") != FORMAT_VERSION:
        raise BackupError("unsupported format_version")
    tables = document.get("tables", {})
    counts = {}
    try:
        for model in reversed(TABLES):
            db.execute(delete(model))
        for model in TABLES:
            rows = tables.get(model.__tablename__, [])
            db.add_all(model(**dict_to_row(model, row)) for row in rows)
            db.flush()
            counts[model.__tablename__] = len(rows)
        reset_id_sequences(db)
        db.commit()
    except Exception as error:
        db.rollback()
        raise BackupError(f"import failed: {error}") from error
    return counts


def reset_id_sequences(db: Session) -> None:
    """PostgreSQL: move id sequences past the imported ids, so new records do not collide."""
    if db.get_bind().dialect.name != "postgresql":
        return
    for model in TABLES:
        if "id" not in model.__table__.columns:
            continue
        table = model.__tablename__
        db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                        f"COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM {table}"))


def create_backup(db: Session) -> str:
    """Write the export document to a new file in the backup directory."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    name = "backup-" + utc_now().strftime("%Y%m%d-%H%M%S-%f") + ".json"
    (BACKUP_DIR / name).write_text(json.dumps(export_data(db), ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    return name


def list_backups() -> list[str]:
    """Names of the existing backup files, newest first."""
    if not BACKUP_DIR.exists():
        return []
    return sorted((path.name for path in BACKUP_DIR.glob("backup-*.json")), reverse=True)


def restore_backup(db: Session, name: str) -> dict[str, int]:
    """Import data from a backup file chosen by name."""
    if name not in list_backups():
        raise BackupError(f"backup {name} not found")
    document = json.loads((BACKUP_DIR / name).read_text(encoding="utf-8"))
    return import_data(db, document)


def row_to_dict(row) -> dict:
    """ORM object -> dict; dates and times are written in ISO 8601."""
    result = {}
    for column in row.__table__.columns:
        value = getattr(row, column.key)
        result[column.key] = value.isoformat() if isinstance(value, (date, datetime)) else value
    return result


def dict_to_row(model, data: dict) -> dict:
    """Dict from an export file -> ORM constructor arguments; ISO strings become dates."""
    values = {}
    for column in model.__table__.columns:
        if column.key not in data:
            continue
        value = data[column.key]
        if value is not None and isinstance(column.type, DateTime):
            value = datetime.fromisoformat(value)
        elif value is not None and isinstance(column.type, Date):
            value = date.fromisoformat(value)
        values[column.key] = value
    return values
