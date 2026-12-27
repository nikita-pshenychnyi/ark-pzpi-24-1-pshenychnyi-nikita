"""Check of a returned sensor kit: missing modules and case temperature.

The module demonstrates the PEP 8 and PEP 257 conventions on the same
logic as code_examples_bad.py.
"""
from dataclasses import dataclass

MAX_CASE_TEMPERATURE_C = 45.0


@dataclass
class KitChecker:
    """Compares the planned contents of a kit with the scanned NFC tags."""

    planned_uids: set[str]
    case_temperature_c: float

    def find_missing(self, scanned_uids: set[str]) -> set[str]:
        """Return the planned module tags that were not scanned."""
        return self.planned_uids - scanned_uids

    def is_complete(self, scanned_uids: set[str]) -> bool:
        """Return True when every planned module is present in the kit."""
        return not self.find_missing(scanned_uids)

    def is_overheated(self) -> bool:
        """Return True when the case is hotter than the allowed limit."""
        return self.case_temperature_c > MAX_CASE_TEMPERATURE_C


def completeness_percent(present_count: int, planned_count: int) -> float:
    """Return the share of present modules in percent.

    Raises:
        ValueError: if the kit has no planned modules.
    """
    if planned_count == 0:
        raise ValueError("planned_count must be greater than zero")
    return present_count / planned_count * 100


def build_overheat_alarm(reading: dict) -> str:
    """Return an alarm text for an overheated kit or an empty string."""
    temperature = reading.get("temperature")
    kit_code = reading.get("kit")
    if temperature is None or kit_code is None:
        return ""
    if temperature <= MAX_CASE_TEMPERATURE_C:
        return ""
    return f"alarm for kit {kit_code}: temperature {temperature} C"


if __name__ == "__main__":
    checker = KitChecker({"04A1", "04A2", "04A3"}, case_temperature_c=21.5)
    scanned = {"04A1", "04A3"}
    print("missing:", sorted(checker.find_missing(scanned)))
    print("complete:", checker.is_complete(scanned))
    print("completeness, %:", round(completeness_percent(2, 3), 1))
    hot_reading = {"kit": "KIT-001", "temperature": 50}
    print("alarm:", build_overheat_alarm(hot_reading))
