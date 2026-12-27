"""Demo data for the IoT client video: a kit with three modules issued to an expedition.

Run after the server has started: python seed_demo.py
"""
import json
import ssl
import urllib.error
import urllib.request

from config import DeviceConfig

CONFIG = DeviceConfig.load()  # the deployment writes the HTTPS address and certificate here
SERVER = CONFIG.get("server_url")
CONTEXT = ssl.create_default_context(cafile=CONFIG.get("ca_file") or None) \
    if SERVER.startswith("https") else None


def post(path, body):
    request = urllib.request.Request(SERVER + path, data=json.dumps(body).encode(),
                                     method="POST",
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5, context=CONTEXT) as response:
        return json.loads(response.read())


def main():
    user = post("/api/users", {"full_name": "Олена Коваль", "email": "olena@example.com",
                               "role": "leader"})
    expedition = post("/api/expeditions", {
        "name": "Сіверський Донець 2026", "region": "Харківська обл.",
        "start_date": "2026-06-01", "end_date": "2026-06-14", "leader_id": user["id"]})
    kit = post("/api/kits", {"code": "KIT-001", "name": "Комплект якості води"})
    for uid, module_type in (("04A1B2C3", "turbidity"), ("04A1B2C4", "gps"),
                             ("04A1B2C5", "battery")):
        post("/api/modules", {"kit_id": kit["id"], "nfc_uid": uid,
                              "module_type": module_type, "serial_number": "SN-" + uid})
    post("/api/operations/issue", {"kit_id": kit["id"], "expedition_id": expedition["id"],
                                   "user_id": user["id"]})
    print("Створено комплект KIT-001 (id={}) з 3 модулями та видано його.".format(kit["id"]))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        if error.code != 409:
            raise
        print("Демонстраційні дані вже створено (перезапустіть сервер для чистої БД).")
