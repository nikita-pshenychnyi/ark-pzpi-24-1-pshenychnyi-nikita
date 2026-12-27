"""Functional tests: the emulated IoT client works with the real server application."""
import pytest
from fastapi.testclient import TestClient

from api_client import ServerClient, ServerError, ServerUnavailable
from app.main import app
from config import DeviceConfig
from device import CaseDevice
from hal_sim import SimulatedHardware

DEVICE = {"X-Device-Token": "device-dev-token"}


@pytest.fixture(scope="module")
def server():
    with TestClient(app) as client:
        user = client.post("/api/users", json={
            "full_name": "Ольга Тест", "email": "olha.iot@example.com",
            "role": "member"}).json()
        expedition = client.post("/api/expeditions", json={
            "name": "Псел 2026", "region": "Сумська обл.", "start_date": "2026-08-01",
            "end_date": "2026-08-05", "leader_id": user["id"]}).json()
        kit = client.post("/api/kits", json={"code": "KIT-IOT", "name": "Кейс IoT"}).json()
        for uid in ("T001", "T002", "T003"):
            client.post("/api/modules", json={"kit_id": kit["id"], "nfc_uid": uid,
                                              "module_type": "logger",
                                              "serial_number": "SN-" + uid})
        client.post("/api/operations/issue", json={
            "kit_id": kit["id"], "expedition_id": expedition["id"], "user_id": user["id"]})
        yield client, kit["id"]


def make_device(server, tmp_path, online=True):
    client, kit_id = server

    def transport(method, url, body, headers):
        if not hardware.online:
            raise ServerUnavailable("network is down")
        path = url.split("://", 1)[1].split("/", 1)[1]
        response = client.request(method, "/" + path, json=body, headers=headers)
        return response.status_code, response.json()

    config = DeviceConfig({"kit_id": kit_id, "scan_threshold": 1},
                          path=str(tmp_path / "config.json"))
    hardware = SimulatedHardware(seed=3)
    hardware.read_probability = 1.0
    hardware.tags = {"T001", "T002", "T003"}
    hardware.online = online
    return CaseDevice(config, hardware, ServerClient(config, transport))


def test_device_token_is_required(server):
    client, kit_id = server
    assert client.get(f"/api/iot/kits/{kit_id}/config").status_code == 403
    assert client.get(f"/api/iot/kits/{kit_id}/config", headers=DEVICE).status_code == 200


def test_sync_downloads_plan(server, tmp_path):
    device = make_device(server, tmp_path)
    result = device.sync()
    assert result["synced"] is True
    assert result["planned_uids"] == ["T001", "T002", "T003"]
    assert DeviceConfig.load(device.config.path).get("planned_uids") == ["T001", "T002", "T003"]


def test_offline_buffer_then_flush(server, tmp_path):
    device = make_device(server, tmp_path, online=False)
    for _ in range(4):
        device.measure()
    assert device.flush()["reason"] == "offline"
    assert len(device.buffer) == 4
    device.hardware.online = True
    result = device.flush()
    assert (result["from_raw"], result["sent"], result["buffered"]) == (4, 1, 0)
    readings = server[0].get("/api/readings").json()
    assert any(r["kit_id"] == server[1] for r in readings)


def test_overheat_turns_led_yellow(server, tmp_path):
    device = make_device(server, tmp_path)
    device.sync()
    device.scan()
    device.config.set("ema_alpha", 1.0)
    device.apply_settings()
    device.hardware.temperature_c = 60
    device.hardware.noise_c = 0
    measured = device.measure()
    assert measured["alarm"] is True and device.hardware.led == "yellow"
    assert measured["exposure_degree_minutes"] == 15.0  # (60 - 45) °C * 1 min


def test_return_with_missing_module(server, tmp_path):
    device = make_device(server, tmp_path)
    device.sync()
    device.hardware.tags.discard("T003")
    result = device.report_return()
    assert result["local"]["missing"] == ["T003"]
    assert device.hardware.led == "red"
    assert result["server"]["kit_status"] == "incomplete"
    assert result["server"]["missing_modules"] == ["T003"]
    with pytest.raises(ServerError):  # the kit is no longer issued
        device.client.report_return(["T001"], 20)
