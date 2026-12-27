"""Business logic API: kit issue and return check, statistics (Lab 3)."""
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from . import i18n, schemas
from .crud import EntityNotFoundError
from .database import get_db
from .services import analytics, inventory

router = APIRouter(prefix="/api", tags=["business logic"])


def request_locale(accept_language: str | None = Header(default=None)) -> str:
    """Response language from the Accept-Language header (uk by default)."""
    return i18n.pick_locale(accept_language)


def run(action):
    """Map business exceptions to HTTP status codes."""
    try:
        return action()
    except EntityNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except inventory.BusinessRuleError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.post("/operations/issue", response_model=schemas.CheckoutRead,
             status_code=status.HTTP_201_CREATED)
def issue_kit(data: schemas.IssueRequest, db: Session = Depends(get_db),
              locale: str = Depends(request_locale)):
    """Issue a ready kit to an expedition member."""
    return run(lambda: inventory.issue_kit(db, data.kit_id, data.expedition_id,
                                           data.user_id, locale))


@router.post("/operations/return/{checkout_id}", response_model=schemas.ReturnResult)
def return_kit(checkout_id: int, data: schemas.ReturnRequest,
               db: Session = Depends(get_db), locale: str = Depends(request_locale)):
    """Return check: compare NFC tags read by the IoT case with the kit plan."""
    return run(lambda: inventory.return_kit(db, checkout_id, data.scanned_uids,
                                            data.case_temperature_c, locale))


@router.get("/analytics/returns")
def return_statistics(db: Session = Depends(get_db)):
    """Share of full returns, mean and median return time, lost modules."""
    return analytics.return_statistics(db)


@router.get("/analytics/kits/{kit_id}/temperature")
def temperature_statistics(kit_id: int,
                           units: Literal["metric", "imperial"] | None = None,
                           db: Session = Depends(get_db)):
    """Statistics and trend of the case temperature of a kit."""
    return run(lambda: analytics.temperature_statistics(db, kit_id, units))


@router.get("/analytics/modules/risk")
def module_loss_risk(top: int = 10, db: Session = Depends(get_db)):
    """Modules ranked by estimated loss risk."""
    return analytics.module_loss_risk(db, top)
