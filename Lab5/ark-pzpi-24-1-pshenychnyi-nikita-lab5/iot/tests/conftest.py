"""Test setup: import paths of the IoT client and the server, temporary database."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "server"))

TEST_DIR = tempfile.mkdtemp()
os.environ["FIELDKIT_DB_URL"] = "sqlite:///" + os.path.join(TEST_DIR, "iot.db")
os.environ["FIELDKIT_BACKUP_DIR"] = os.path.join(TEST_DIR, "backups")
os.environ["FIELDKIT_DEVICE_TOKEN"] = "device-dev-token"
