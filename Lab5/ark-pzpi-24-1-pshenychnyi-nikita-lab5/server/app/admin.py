"""Administration API (Labs 3, 5): settings, users, export/import, backups, certificate."""
import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from . import i18n, models, schemas
from .crud import EntityNotFoundError, Repository
from .database import get_db
from .services import backup, certificates
from .services.settings import read_settings, write_settings


def require_admin(x_admin_token: str | None = Header(default=None),
                  accept_language: str | None = Header(default=None)) -> None:
    """Allow the request only with the administrator token (constant-time check)."""
    expected = os.getenv("FIELDKIT_ADMIN_TOKEN", "admin-dev-token")
    if not x_admin_token or not secrets.compare_digest(x_admin_token, expected):
        locale = i18n.pick_locale(accept_language)
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            i18n.translate("forbidden", locale))


router = APIRouter(prefix="/api/admin", tags=["administration"],
                   dependencies=[Depends(require_admin)])


def run(action):
    """Map service exceptions to HTTP status codes."""
    try:
        return action()
    except EntityNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except backup.BackupError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    except certificates.CertificateError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    """Current system settings."""
    return read_settings(db)


@router.put("/settings")
def update_settings(data: schemas.SettingsUpdate, db: Session = Depends(get_db)):
    """Change settings: temperature range, default language, units, time zone."""
    changes = {key: str(value)
               for key, value in data.model_dump(exclude_none=True).items()}
    merged = {**read_settings(db), **changes}
    if (float(merged["min_case_temperature_c"])
            >= float(merged["max_case_temperature_c"])):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "min_case_temperature_c must be less than "
                            "max_case_temperature_c")
    return write_settings(db, changes)


@router.patch("/users/{user_id}/role", response_model=schemas.UserRead)
def change_role(user_id: int, data: schemas.RoleUpdate,
                db: Session = Depends(get_db)):
    """Grant a user another role."""
    return run(lambda: Repository(models.User).update(db, user_id, data))


@router.post("/users/{user_id}/anonymize", response_model=schemas.UserRead)
def anonymize_user(user_id: int, db: Session = Depends(get_db)):
    """GDPR right to erasure: replace personal data, keep the checkout history."""
    def action():
        user = Repository(models.User).get(db, user_id)
        user.full_name = f"Anonymized user {user.id}"
        user.email = f"deleted-{user.id}@anonymized.example.com"
        db.commit()
        db.refresh(user)
        return user
    return run(action)


@router.get("/export")
def export_data(db: Session = Depends(get_db)):
    """All data and settings as one JSON document."""
    return backup.export_data(db)


@router.post("/import")
def import_data(document: dict, db: Session = Depends(get_db)):
    """Replace all data with an exported JSON document."""
    return run(lambda: backup.import_data(db, document))


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def create_backup(db: Session = Depends(get_db)):
    """Create a backup copy of data and settings."""
    return {"name": backup.create_backup(db)}


@router.get("/backups")
def list_backups():
    """Existing backup copies, newest first."""
    return backup.list_backups()


@router.post("/backups/{name}/restore")
def restore_backup(name: str, db: Session = Depends(get_db)):
    """Restore data and settings from a backup copy."""
    return run(lambda: backup.restore_backup(db, name))


@router.get("/certificate")
def certificate_info():
    """TLS certificate of the server: hosts, validity period, renewal recommendation."""
    return run(lambda: certificates.certificate_info(certificates.certificate_paths()[0]))


@router.post("/certificate/renew")
def renew_certificate(days: int = Query(default=365, ge=30, le=825)):
    """Issue a new certificate for the same hosts (takes effect after a restart)."""
    return run(lambda: certificates.renew_certificate(days))
