"""Check of a returned sensor kit after refactoring."""
MIN_CASE_TEMPERATURE_C = -20
MAX_CASE_TEMPERATURE_C = 45
STATUS_LOST = "lost"
KIT_READY = "ready"
KIT_INCOMPLETE = "incomplete"
KIT_SERVICE = "service"


def check_returned_kit(kit: dict, scanned_uids: set[str],
                       case_temperature_c: float) -> dict:
    """Compare a returned kit with its plan and choose the new kit status."""
    expected_uids = active_module_uids(kit)
    missing_uids = [uid for uid in expected_uids if uid not in scanned_uids]
    return {
        "kit": kit["code"],
        "missing": missing_uids,
        "percent": completeness_percent(len(expected_uids), len(missing_uids)),
        "status": kit_status(missing_uids, case_temperature_c),
    }


def active_module_uids(kit: dict) -> list[str]:
    """NFC tags of the modules expected in the kit (not written off)."""
    return [module["uid"] for module in kit["modules"]
            if module["status"] != STATUS_LOST]


def completeness_percent(expected_count: int, missing_count: int) -> float:
    """Share of returned modules, in percent."""
    if expected_count == 0:
        return 100.0
    return round((expected_count - missing_count) / expected_count * 100, 1)


def kit_status(missing_uids: list[str], case_temperature_c: float) -> str:
    """New status of the kit after the return check."""
    if missing_uids:
        return KIT_INCOMPLETE
    if is_temperature_allowed(case_temperature_c):
        return KIT_READY
    return KIT_SERVICE


def is_temperature_allowed(case_temperature_c: float) -> bool:
    """True when the case temperature is inside the allowed range."""
    return (MIN_CASE_TEMPERATURE_C <= case_temperature_c
            <= MAX_CASE_TEMPERATURE_C)
