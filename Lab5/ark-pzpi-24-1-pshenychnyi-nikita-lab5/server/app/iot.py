"""API for the IoT client of the kit case (Lab 4): configuration, readings, return check."""
import os
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import i18n, schemas
from .crud import EntityNotFoundError, Repository
from .database import get_db
from .models import Checkout, Kit, SensorReading, utc_now
from .services import inventory
from .services.settings import temperature_range


def require_device(x_device_token: str | None = Header(default=None)) -> None:
    """Allow the request only with the device token (constant-time check)."""
    expected = os.getenv("FIELDKIT_DEVICE_TOKEN", "device-dev-token")
    if not x_device_token or not secrets.compare_digest(x_device_token, expected):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "device token is required")


router = APIRouter(prefix="/api/iot", tags=["iot client"],
                   dependencies=[Depends(require_device)])


class DeviceReading(BaseModel):
    temperature_c: float = Field(ge=-60, le=100)
    modules_present: int = Field(ge=0)
    recorded_at: datetime | None = None  # time of the measurement kept in the device buffer


class ReadingBatch(BaseModel):
    readings: list[DeviceReading] = Field(min_length=1, max_length=500)


def get_kit(db: Session, kit_id: int) -> Kit:
    """Kit by id or HTTP 404."""
    try:
        return Repository(Kit).get(db, kit_id)
    except EntityNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get("/kits/{kit_id}/config")
def kit_config(kit_id: int, db: Session = Depends(get_db)):
    """Data the device needs to work offline: kit plan and allowed temperature range."""
    kit = get_kit(db, kit_id)
    min_c, max_c = temperature_range(db)
    return {
        "kit_id": kit.id,
        "kit_code": kit.code,
        "planned_uids": [m.nfc_uid for m in kit.modules if m.status != inventory.MODULE_LOST],
        "min_case_temperature_c": min_c,
        "max_case_temperature_c": max_c,
        "server_time": utc_now().isoformat(),
    }


@router.post("/kits/{kit_id}/readings", status_code=status.HTTP_201_CREATED)
def upload_readings(kit_id: int, batch: ReadingBatch, db: Session = Depends(get_db)):
    """Store a batch of readings collected by the device (also those buffered offline)."""
    get_kit(db, kit_id)
    for reading in batch.readings:
        db.add(SensorReading(kit_id=kit_id, temperature_c=reading.temperature_c,
                             modules_present=reading.modules_present,
                             recorded_at=reading.recorded_at or utc_now()))
    db.commit()
    return {"accepted": len(batch.readings)}


@router.post("/kits/{kit_id}/return", response_model=schemas.ReturnResult)
def return_kit(kit_id: int, data: schemas.ReturnRequest, db: Session = Depends(get_db),
               accept_language: str | None = Header(default=None)):
    """Return check started by the device: finds the open checkout of the kit."""
    get_kit(db, kit_id)
    checkout = db.scalars(select(Checkout).where(Checkout.kit_id == kit_id,
                                                 Checkout.returned_at.is_(None))).first()
    if checkout is None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"kit id={kit_id} is not issued")
    locale = i18n.pick_locale(accept_language)
    try:
        return inventory.return_kit(db, checkout.id, data.scanned_uids,
                                    data.case_temperature_c, locale)
    except inventory.BusinessRuleError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
