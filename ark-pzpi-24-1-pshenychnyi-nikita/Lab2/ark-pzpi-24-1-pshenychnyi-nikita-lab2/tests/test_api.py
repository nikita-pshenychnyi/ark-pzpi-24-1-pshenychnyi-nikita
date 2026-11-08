"""Functional tests: API <-> database interaction for every resource."""
import os
import tempfile

import pytest

os.environ["FIELDKIT_DB_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def seeded(client):
    """Create one record of each entity and return their ids."""
    leader = client.post("/api/users", json={
        "full_name": "Олена Коваль", "email": "leader@example.com", "role": "leader"}).json()
    expedition = client.post("/api/expeditions", json={
        "name": "Сіверський Донець 2026", "region": "Харківська обл.",
        "start_date": "2026-06-01", "end_date": "2026-06-14", "leader_id": leader["id"]}).json()
    kit = client.post("/api/kits", json={"code": "KIT-001", "name": "Комплект якості води"}).json()
    module = client.post("/api/modules", json={
        "kit_id": kit["id"], "nfc_uid": "04A1B2C3", "module_type": "turbidity",
        "serial_number": "TB-1001"}).json()
    checkout = client.post("/api/checkouts", json={
        "kit_id": kit["id"], "expedition_id": expedition["id"], "user_id": leader["id"]}).json()
    return {"user": leader, "expedition": expedition, "kit": kit, "module": module, "checkout": checkout}


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_create_and_read_all_entities(client, seeded):
    for resource, key in [("users", "user"), ("expeditions", "expedition"), ("kits", "kit"),
                          ("modules", "module"), ("checkouts", "checkout")]:
        response = client.get(f"/api/{resource}/{seeded[key]['id']}")
        assert response.status_code == 200, resource
        assert response.json() == seeded[key]


def test_kit_modules(client, seeded):
    response = client.get(f"/api/kits/{seeded['kit']['id']}/modules")
    assert [m["nfc_uid"] for m in response.json()] == ["04A1B2C3"]


def test_update_kit_status(client, seeded):
    response = client.patch(f"/api/kits/{seeded['kit']['id']}", json={"status": "issued"})
    assert response.status_code == 200
    assert response.json()["status"] == "issued"


def test_discrepancy_lifecycle(client, seeded):
    created = client.post("/api/discrepancies", json={
        "checkout_id": seeded["checkout"]["id"], "module_id": seeded["module"]["id"], "kind": "missing"})
    assert created.status_code == 201
    resolved = client.patch(f"/api/discrepancies/{created.json()['id']}", json={"resolved": True})
    assert resolved.json()["resolved"] is True


def test_sensor_reading_from_iot(client, seeded):
    response = client.post("/api/readings", json={
        "kit_id": seeded["kit"]["id"], "temperature_c": 21.5, "modules_present": 1})
    assert response.status_code == 201
    assert response.json()["recorded_at"]


def test_delete_and_not_found(client):
    kit = client.post("/api/kits", json={"code": "KIT-DEL", "name": "Тимчасовий"}).json()
    assert client.delete(f"/api/kits/{kit['id']}").status_code == 204
    assert client.get(f"/api/kits/{kit['id']}").status_code == 404


def test_duplicate_email_conflict(client, seeded):
    response = client.post("/api/users", json={
        "full_name": "Дубль", "email": "leader@example.com", "role": "member"})
    assert response.status_code == 409


def test_unknown_foreign_key_conflict(client):
    response = client.post("/api/modules", json={
        "kit_id": 9999, "nfc_uid": "FFFF0000", "module_type": "gps", "serial_number": "X"})
    assert response.status_code == 409


def test_validation_error(client):
    response = client.post("/api/users", json={"full_name": "", "email": "bad", "role": "boss"})
    assert response.status_code == 422
