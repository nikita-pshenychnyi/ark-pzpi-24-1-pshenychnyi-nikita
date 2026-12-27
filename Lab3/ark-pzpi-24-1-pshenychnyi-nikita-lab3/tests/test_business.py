"""Functional tests of the business logic: issue, return check, statistics."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics import linear_trend, percent
from app.services.inventory import choose_kit_status, completeness_percent


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def kit(client):
    """A kit with three modules, a leader and an expedition."""
    user = client.post("/api/users", json={
        "full_name": "Іван Бондар", "email": "ivan.lab3@example.com",
        "role": "member"}).json()
    expedition = client.post("/api/expeditions", json={
        "name": "Ворскла 2026", "region": "Полтавська обл.",
        "start_date": "2026-07-01", "end_date": "2026-07-10",
        "leader_id": user["id"]}).json()
    kit = client.post("/api/kits", json={
        "code": "KIT-L3", "name": "Комплект для ЛР3"}).json()
    for uid, module_type in [("L3-01", "gps"), ("L3-02", "turbidity"),
                             ("L3-03", "battery")]:
        client.post("/api/modules", json={
            "kit_id": kit["id"], "nfc_uid": uid, "module_type": module_type,
            "serial_number": "SN-" + uid})
    return {"kit": kit["id"], "user": user["id"], "expedition": expedition["id"]}


def issue(client, kit):
    return client.post("/api/operations/issue", json={
        "kit_id": kit["kit"], "expedition_id": kit["expedition"],
        "user_id": kit["user"]})


def test_math_helpers():
    assert completeness_percent(3, 1) == 66.7
    assert completeness_percent(0, 0) == 100.0
    assert choose_kit_status(1, True) == "incomplete"
    assert choose_kit_status(0, False) == "service"
    assert choose_kit_status(0, True) == "ready"
    assert linear_trend([0, 1, 2], [10, 12, 14]) == 2.0
    assert percent(1, 4) == 25.0


def test_full_return_makes_kit_ready(client, kit):
    checkout = issue(client, kit)
    assert checkout.status_code == 201
    assert client.get(f"/api/kits/{kit['kit']}").json()["status"] == "issued"
    assert issue(client, kit).status_code == 409  # already issued

    result = client.post(f"/api/operations/return/{checkout.json()['id']}", json={
        "scanned_uids": ["L3-01", "L3-02", "L3-03"], "case_temperature_c": 20})
    body = result.json()
    assert result.status_code == 200
    assert body["completeness_percent"] == 100.0
    assert body["kit_status"] == "ready"
    assert "повернуто повністю" in body["explanation"]


def test_missing_module_creates_discrepancy(client, kit):
    checkout_id = issue(client, kit).json()["id"]
    result = client.post(
        f"/api/operations/return/{checkout_id}",
        json={"scanned_uids": ["L3-02", "L3-03", "FOREIGN"],
              "case_temperature_c": 50},
        headers={"Accept-Language": "en-US,en;q=0.9"}).json()
    assert result["missing_modules"] == ["L3-01"]
    assert result["unknown_uids"] == ["FOREIGN"]
    assert result["completeness_percent"] == 66.7
    assert result["temperature_allowed"] is False
    assert result["kit_status"] == "incomplete"
    assert "Kit KIT-L3 is missing modules: gps (SN-L3-01)" in result["explanation"]
    assert "Іван Бондар" in result["explanation"]
    discrepancies = client.get("/api/discrepancies").json()
    assert any(d["checkout_id"] == checkout_id and d["kind"] == "missing"
               for d in discrepancies)
    repeat = client.post(f"/api/operations/return/{checkout_id}", json={
        "scanned_uids": [], "case_temperature_c": 20})
    assert repeat.status_code == 409


def test_incomplete_kit_cannot_be_issued(client, kit):
    response = issue(client, kit)
    assert response.status_code == 409
    assert "не можна видати" in response.json()["detail"]


def test_return_statistics(client, kit):
    stats = client.get("/api/analytics/returns").json()
    assert stats["closed_checkouts"] >= 2
    assert 0 < stats["full_return_rate_percent"] < 100
    assert stats["lost_modules"] >= 1
    assert stats["mean_return_hours"] >= 0


def test_temperature_statistics_and_units(client, kit):
    for value in (10, 20, 30, 60):
        client.post("/api/readings", json={
            "kit_id": kit["kit"], "temperature_c": value, "modules_present": 3})
    metric = client.get(f"/api/analytics/kits/{kit['kit']}/temperature").json()
    assert metric["count"] == 4
    assert metric["mean"] == 30.0
    assert metric["out_of_range"] == 1
    assert metric["out_of_range_percent"] == 25.0
    imperial = client.get(f"/api/analytics/kits/{kit['kit']}/temperature",
                          params={"units": "imperial"}).json()
    assert imperial["mean"] == 86.0
    assert client.get("/api/analytics/kits/999/temperature").status_code == 404


def test_module_loss_risk(client, kit):
    ranking = client.get("/api/analytics/modules/risk", params={"top": 100}).json()
    risks = [item["risk"] for item in ranking]
    assert risks == sorted(risks, reverse=True)
    lost = next(item for item in ranking if item["nfc_uid"] == "L3-01")
    kept = next(item for item in ranking if item["nfc_uid"] == "L3-02")
    assert (lost["issues"], lost["losses"]) == (2, 1)
    assert lost["risk"] == round((1 + 1) / (2 + 2), 3)
    assert kept["risk"] == round((0 + 1) / (2 + 2), 3)
