"""Business logic of issuing a kit and checking it on return (reconciliation)."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from .. import i18n
from ..crud import EntityNotFoundError, Repository
from ..models import Checkout, Discrepancy, Expedition, Kit, Module, User, utc_now
from .settings import read_settings, temperature_range

KIT_READY = "ready"
KIT_ISSUED = "issued"
KIT_INCOMPLETE = "incomplete"
KIT_SERVICE = "service"
MODULE_LOST = "lost"


class BusinessRuleError(Exception):
    """Raised when an operation breaks a business rule (HTTP 409)."""


@dataclass
class ReturnReport:
    """Result of the kit return check."""
    checkout_id: int
    kit_code: str
    expected_count: int
    returned_count: int
    completeness_percent: float
    missing_modules: list[str]
    unknown_uids: list[str]
    temperature_allowed: bool
    kit_status: str
    explanation: str
    returned_at_local: str


def completeness_percent(expected_count: int, missing_count: int) -> float:
    """Share of returned modules in percent, rounded to 0.1."""
    if expected_count == 0:
        return 100.0
    return round((expected_count - missing_count) / expected_count * 100, 1)


def choose_kit_status(missing_count: int, temperature_allowed: bool) -> str:
    """New kit status: incomplete has priority over service, otherwise ready."""
    if missing_count:
        return KIT_INCOMPLETE
    return KIT_READY if temperature_allowed else KIT_SERVICE


def issue_kit(db: Session, kit_id: int, expedition_id: int, user_id: int,
              locale: str) -> Checkout:
    """Issue a ready kit to a person: create a checkout and mark the kit as issued."""
    kit = Repository(Kit).get(db, kit_id)
    Repository(Expedition).get(db, expedition_id)
    Repository(User).get(db, user_id)
    if kit.status != KIT_READY:
        raise BusinessRuleError(i18n.translate(
            "kit_not_ready", locale, code=kit.code, status=kit.status))
    checkout = Checkout(kit_id=kit_id, expedition_id=expedition_id, user_id=user_id)
    kit.status = KIT_ISSUED
    db.add(checkout)
    db.commit()
    db.refresh(checkout)
    return checkout


def return_kit(db: Session, checkout_id: int, scanned_uids: list[str],
               case_temperature_c: float, locale: str) -> ReturnReport:
    """Compare scanned NFC tags with the kit plan, record discrepancies, close the checkout."""
    checkout = Repository(Checkout).get(db, checkout_id)
    if checkout.returned_at is not None:
        raise BusinessRuleError(i18n.translate(
            "already_returned", locale, checkout_id=checkout_id))
    kit = db.get(Kit, checkout.kit_id)
    expected = [module for module in kit.modules if module.status != MODULE_LOST]
    scanned = set(scanned_uids)
    missing = [module for module in expected if module.nfc_uid not in scanned]
    unknown_uids = sorted(scanned - {module.nfc_uid for module in kit.modules})

    min_c, max_c = temperature_range(db)
    temperature_allowed = min_c <= case_temperature_c <= max_c
    for module in missing:
        module.status = MODULE_LOST
        db.add(Discrepancy(checkout_id=checkout.id, module_id=module.id, kind="missing",
                           note=f"{module.module_type} {module.serial_number}"))
    kit.status = choose_kit_status(len(missing), temperature_allowed)
    checkout.returned_at = utc_now()
    db.commit()

    settings = read_settings(db)
    percent = completeness_percent(len(expected), len(missing))
    return ReturnReport(
        checkout_id=checkout.id,
        kit_code=kit.code,
        expected_count=len(expected),
        returned_count=len(expected) - len(missing),
        completeness_percent=percent,
        missing_modules=[module.nfc_uid for module in missing],
        unknown_uids=unknown_uids,
        temperature_allowed=temperature_allowed,
        kit_status=kit.status,
        explanation=explain(db, checkout, kit, missing, percent, case_temperature_c,
                            temperature_allowed, locale, settings["units"]),
        returned_at_local=i18n.to_local_time(checkout.returned_at, settings["time_zone"]),
    )


def explain(db: Session, checkout: Checkout, kit: Kit, missing: list[Module],
            percent: float, case_temperature_c: float, temperature_allowed: bool,
            locale: str, units: str) -> str:
    """Human-readable explanation of the return result in the user's language."""
    if missing:
        person = db.get(User, checkout.user_id)
        expedition = db.get(Expedition, checkout.expedition_id)
        modules = ", ".join(f"{m.module_type} ({m.serial_number})" for m in missing)
        text = i18n.translate("kit_missing", locale, code=kit.code, modules=modules,
                              person=person.full_name, expedition=expedition.name)
    else:
        text = i18n.translate("kit_complete", locale, code=kit.code, percent=percent)
    if not temperature_allowed:
        temperature = i18n.format_temperature(case_temperature_c, units)
        text += " " + i18n.translate("temperature_bad", locale, temperature=temperature)
    return text


__all__ = ["BusinessRuleError", "EntityNotFoundError", "ReturnReport", "issue_kit",
           "return_kit"]
