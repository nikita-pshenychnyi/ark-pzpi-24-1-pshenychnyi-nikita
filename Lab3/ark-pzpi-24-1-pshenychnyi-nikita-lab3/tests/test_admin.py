"""Functional tests of the administration functions."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

ADMIN = {"X-Admin-Token": "test-admin-token"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def user_id(client):
    return client.post("/api/users", json={
        "full_name": "Марта Левчук", "email": "marta.admin@example.com",
        "role": "member"}).json()["id"]


def test_admin_token_is_required(client):
    assert client.get("/api/admin/settings").status_code == 403
    wrong = client.get("/api/admin/settings", headers={"X-Admin-Token": "bad"})
    assert wrong.status_code == 403
    english = client.get("/api/admin/settings", headers={"Accept-Language": "en"})
    assert english.json()["detail"] == "Administrator token is required."


def test_settings(client):
    defaults = client.get("/api/admin/settings", headers=ADMIN).json()
    assert defaults["max_case_temperature_c"] == "45"
    changed = client.put("/api/admin/settings", headers=ADMIN, json={
        "max_case_temperature_c": 40, "units": "imperial"}).json()
    assert changed["max_case_temperature_c"] == "40.0"
    assert changed["units"] == "imperial"
    invalid = client.put("/api/admin/settings", headers=ADMIN,
                         json={"min_case_temperature_c": 41})
    assert invalid.status_code == 422
    client.put("/api/admin/settings", headers=ADMIN, json={
        "max_case_temperature_c": 45, "units": "metric"})


def test_user_role_and_anonymize(client, user_id):
    role = client.patch(f"/api/admin/users/{user_id}/role", headers=ADMIN,
                        json={"role": "storekeeper"})
    assert role.json()["role"] == "storekeeper"
    anonymous = client.post(f"/api/admin/users/{user_id}/anonymize",
                            headers=ADMIN).json()
    assert anonymous["full_name"] == f"Anonymized user {user_id}"
    assert "marta" not in anonymous["email"]
    missing = client.post("/api/admin/users/999/anonymize", headers=ADMIN)
    assert missing.status_code == 404


def test_export_and_import(client, user_id):
    exported = client.get("/api/admin/export", headers=ADMIN).json()
    assert exported["format_version"] == 1
    users_before = len(exported["tables"]["users"])
    client.post("/api/users", json={
        "full_name": "Тимчасовий", "email": "temp.admin@example.com",
        "role": "member"})
    counts = client.post("/api/admin/import", headers=ADMIN, json=exported).json()
    assert counts["users"] == users_before
    assert len(client.get("/api/users").json()) == users_before
    bad = client.post("/api/admin/import", headers=ADMIN,
                      json={"format_version": 99})
    assert bad.status_code == 400


def test_backup_and_restore(client):
    name = client.post("/api/admin/backups", headers=ADMIN).json()["name"]
    assert name in client.get("/api/admin/backups", headers=ADMIN).json()
    kit = client.post("/api/kits", json={"code": "KIT-TMP", "name": "Тимчасовий"})
    assert kit.status_code == 201
    restored = client.post(f"/api/admin/backups/{name}/restore", headers=ADMIN)
    assert restored.status_code == 200
    codes = [k["code"] for k in client.get("/api/kits").json()]
    assert "KIT-TMP" not in codes
    unknown = client.post("/api/admin/backups/nope.json/restore", headers=ADMIN)
    assert unknown.status_code == 400
