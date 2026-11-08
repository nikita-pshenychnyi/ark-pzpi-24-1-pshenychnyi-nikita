"""Refactoring must not change behaviour: both versions give equal results."""
import pytest

from kit_return_after import check_returned_kit
from kit_return_before import process

KIT = {"code": "KIT-001", "modules": [
    {"uid": "04A1", "status": "ok"},
    {"uid": "04A2", "status": "ok"},
    {"uid": "04A3", "status": "lost"},
]}
EMPTY_KIT = {"code": "KIT-002", "modules": []}


@pytest.mark.parametrize("kit, scanned, temperature", [
    (KIT, {"04A1", "04A2"}, 21.5),     # complete kit -> ready
    (KIT, {"04A1"}, 21.5),             # module missing -> incomplete
    (KIT, {"04A1", "04A2"}, 50.0),     # overheated -> service
    (KIT, {"04A1", "04A2"}, -30.0),    # too cold -> service
    (KIT, set(), 21.5),                # nothing scanned
    (EMPTY_KIT, set(), 21.5),          # kit without modules
])
def test_same_result(kit, scanned, temperature):
    before = process(kit, scanned, temperature)
    after = check_returned_kit(kit, scanned, temperature)
    assert after == before
