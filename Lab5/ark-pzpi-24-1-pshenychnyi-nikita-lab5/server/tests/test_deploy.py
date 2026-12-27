"""Tests of the deployment functions: health information and TLS certificate management."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.certificates import generate_self_signed

ADMIN = {"X-Admin-Token": "test-admin-token"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_reports_database(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "sqlite"
    assert body["version"] == "0.5.0"


def test_certificate_not_configured(client, monkeypatch):
    monkeypatch.delenv("FIELDKIT_TLS_CERT", raising=False)
    assert client.get("/api/admin/certificate", headers=ADMIN).status_code == 404


def test_certificate_info_and_renew(client, monkeypatch, tmp_path):
    cert, key = tmp_path / "server.crt", tmp_path / "server.key"
    generate_self_signed(cert, key, ["localhost", "127.0.0.1"], days=20)
    monkeypatch.setenv("FIELDKIT_TLS_CERT", str(cert))
    monkeypatch.setenv("FIELDKIT_TLS_KEY", str(key))
    info = client.get("/api/admin/certificate", headers=ADMIN).json()
    assert set(info["hosts"]) == {"localhost", "127.0.0.1"}
    assert info["renewal_recommended"] is True  # fewer than 30 days left
    renewed = client.post("/api/admin/certificate/renew", headers=ADMIN,
                          params={"days": 365}).json()
    assert renewed["days_left"] >= 364 and renewed["restart_required"] is True
    assert renewed["sha256"] != info["sha256"]
    assert client.post("/api/admin/certificate/renew", headers=ADMIN,
                       params={"days": 5}).status_code == 422
