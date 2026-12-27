"""Deployment of FieldKit Return on one Windows computer (Lab 5).

Commands (run with the Python of the server virtual environment):
  setup  — secrets in .env, own PostgreSQL cluster, database, TLS certificate, IoT client config
  start  — start PostgreSQL and the HTTPS server
  stop   — stop PostgreSQL
  check  — smoke test of the running deployment
  iot    — write the settings of the IoT client for this deployment
  reset  — recreate the empty database (asks for confirmation; for a repeated demonstration)
"""
import glob
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEPLOY_DIR = Path(__file__).resolve().parent
SERVER_DIR = DEPLOY_DIR.parent / "server"
IOT_DIR = DEPLOY_DIR.parent / "iot"
ENV_FILE = DEPLOY_DIR / ".env"
PG_DATA = DEPLOY_DIR / "pgdata"
LOG_DIR = DEPLOY_DIR / "logs"
CERT_FILE = DEPLOY_DIR / "certs" / "server.crt"
KEY_FILE = DEPLOY_DIR / "certs" / "server.key"
PG_PORT = 5433          # the system PostgreSQL service (5432) is left untouched
HTTPS_PORT = 8443
DB_NAME = "fieldkit"
DB_USER = "fieldkit"


def pg_tool(name):
    """Path to a PostgreSQL utility: PG_BIN or the newest installed version."""
    folders = [os.getenv("PG_BIN", "")] + sorted(
        glob.glob(r"C:\Program Files\PostgreSQL\*\bin"), reverse=True)
    for folder in folders:
        candidate = Path(folder) / (name + ".exe")
        if folder and candidate.exists():
            return str(candidate)
    sys.exit(f"PostgreSQL utility {name} not found; set PG_BIN")


def read_env():
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def lan_address():
    """IP address of this computer in the local network (for the ESP32 device)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # no packet is sent for UDP connect
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def write_env():
    """Generate secrets once; they never appear in the source code."""
    if ENV_FILE.exists():
        print("· .env вже існує — секрети не змінюються")
        return
    password = secrets.token_urlsafe(18)
    lines = [
        "# FieldKit Return deployment settings. Do not commit this file.",
        f"FIELDKIT_DB_URL=postgresql+psycopg://{DB_USER}:{password}@127.0.0.1:{PG_PORT}/{DB_NAME}",
        f"FIELDKIT_DB_PASSWORD={password}",
        f"FIELDKIT_ADMIN_TOKEN={secrets.token_urlsafe(24)}",
        f"FIELDKIT_DEVICE_TOKEN={secrets.token_urlsafe(24)}",
        f"FIELDKIT_BACKUP_DIR={DEPLOY_DIR / 'backups'}",
        f"FIELDKIT_TLS_CERT={CERT_FILE}",
        f"FIELDKIT_TLS_KEY={KEY_FILE}",
        f"FIELDKIT_PORT={HTTPS_PORT}",
    ]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("✓ створено .env з випадковими паролем БД і токенами")


def init_cluster(password):
    """Own PostgreSQL cluster: UTF-8, password authentication, Ukrainian collation if available."""
    if PG_DATA.exists():
        print("· кластер PostgreSQL вже створено")
        return
    password_file = DEPLOY_DIR / "pw.tmp"
    password_file.write_text(password, encoding="utf-8")
    base = [pg_tool("initdb"), "-D", str(PG_DATA), "-U", DB_USER,
            f"--pwfile={password_file}", "-A", "scram-sha-256", "-E", "UTF8"]
    try:
        result = subprocess.run(base + ["--locale-provider=icu", "--icu-locale=uk-UA",
                                        "--locale=C"], capture_output=True, text=True)
        if result.returncode != 0:  # build without ICU: plain C collation
            subprocess.run(base + ["--locale=C"], check=True, capture_output=True)
            print("✓ кластер PostgreSQL створено (порядок сортування C)")
        else:
            print("✓ кластер PostgreSQL створено (порядок сортування ICU uk-UA)")
    finally:
        password_file.unlink(missing_ok=True)


def pg_running():
    return subprocess.run([pg_tool("pg_ctl"), "status", "-D", str(PG_DATA)],
                          capture_output=True).returncode == 0


def start_postgres():
    if pg_running():
        return
    LOG_DIR.mkdir(exist_ok=True)
    # No pipes here: the started server would inherit them and the call would never return.
    subprocess.run([pg_tool("pg_ctl"), "start", "-w", "-D", str(PG_DATA),
                    "-l", str(LOG_DIR / "postgres.log"),
                    "-o", f"-p {PG_PORT} -c listen_addresses=127.0.0.1"],
                   check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    print(f"✓ PostgreSQL запущено на 127.0.0.1:{PG_PORT}")


def create_database(password):
    import psycopg
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=DB_USER, password=password,
                         dbname="postgres", autocommit=True) as connection:
        exists = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                                    (DB_NAME,)).fetchone()
        if exists:
            print("· база даних fieldkit вже існує")
        else:
            connection.execute(f"CREATE DATABASE {DB_NAME}")
            print("✓ створено базу даних fieldkit")


def reset_database(confirm=input):
    """Drop and create the database again; the server must be stopped."""
    if confirm("Усі дані БД fieldkit буде видалено. Введіть yes для підтвердження: ") != "yes":
        print("скасовано")
        return False
    import psycopg
    password = read_env()["FIELDKIT_DB_PASSWORD"]
    start_postgres()
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=DB_USER, password=password,
                         dbname="postgres", autocommit=True) as connection:
        connection.execute(f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)")
    create_database(password)
    return True


def create_certificate():
    if CERT_FILE.exists():
        print("· сертифікат вже існує")
        return
    sys.path.insert(0, str(SERVER_DIR))
    from app.services.certificates import generate_self_signed
    hosts = ["localhost", "127.0.0.1", lan_address()]
    generate_self_signed(CERT_FILE, KEY_FILE, hosts)
    print("✓ створено сертифікат TLS для", ", ".join(hosts))


def configure_iot_client(env):
    """IoT client settings for the deployed server: HTTPS address, certificate, device token."""
    config_path = IOT_DIR / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    config.update({"server_url": f"https://127.0.0.1:{HTTPS_PORT}",
                   "ca_file": str(CERT_FILE), "device_token": env["FIELDKIT_DEVICE_TOKEN"]})
    config_path.write_text(json.dumps(config, indent=1), encoding="utf-8")
    print("✓ налаштовано IoT-клієнт:", config["server_url"])


def setup():
    write_env()
    env = read_env()
    init_cluster(env["FIELDKIT_DB_PASSWORD"])
    start_postgres()
    create_database(env["FIELDKIT_DB_PASSWORD"])
    create_certificate()
    configure_iot_client(env)
    print("\nГотово. Токен адміністратора (для /docs, поле x-admin-token):")
    print("  " + env["FIELDKIT_ADMIN_TOKEN"])


def start():
    env = read_env()
    start_postgres()
    os.environ.update(env)
    os.chdir(SERVER_DIR)
    sys.path.insert(0, str(SERVER_DIR))
    import uvicorn
    print(f"Сервер: https://127.0.0.1:{HTTPS_PORT}/docs  (і https://{lan_address()}:{HTTPS_PORT})")
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(env["FIELDKIT_PORT"]),
                ssl_certfile=env["FIELDKIT_TLS_CERT"], ssl_keyfile=env["FIELDKIT_TLS_KEY"])


def stop():
    if pg_running():
        subprocess.run([pg_tool("pg_ctl"), "stop", "-D", str(PG_DATA), "-m", "fast"],
                       check=True, capture_output=True)
    print("✓ PostgreSQL зупинено")


def request(path, headers=None):
    context = ssl.create_default_context(cafile=str(CERT_FILE))
    url = f"https://127.0.0.1:{HTTPS_PORT}{path}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}),
                                    timeout=5, context=context) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, None


def check():
    """Smoke test: HTTPS with certificate verification, database type, access control."""
    env = read_env()
    results = []
    status, body = request("/api/health")
    results.append(("HTTPS і сертифікат, /api/health", status == 200, body))
    results.append(("СУБД PostgreSQL", bool(body) and body.get("database") == "postgresql",
                    body and body.get("database")))
    status, _ = request("/api/admin/settings")
    results.append(("адміністрування без токена → 403", status == 403, status))
    status, body = request("/api/admin/certificate",
                           {"X-Admin-Token": env["FIELDKIT_ADMIN_TOKEN"]})
    results.append(("сертифікат через API адміністратора", status == 200,
                    body and f"днів до завершення: {body['days_left']}"))
    status, _ = request("/api/iot/kits/1/config", {"X-Device-Token": "wrong"})
    results.append(("IoT API з хибним токеном → 403", status == 403, status))
    for name, passed, detail in results:
        print(("✓ " if passed else "✗ ") + name + f"  [{detail}]")
    return all(passed for _, passed, _ in results)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    actions = {"setup": setup, "start": start, "stop": stop, "check": check,
               "iot": lambda: configure_iot_client(read_env()), "reset": reset_database}
    if command not in actions:
        sys.exit(__doc__)
    outcome = actions[command]()
    sys.exit(0 if outcome is not False else 1)
