"""Shared test setup: a temporary database and backup directory for every run."""
import os
import tempfile

TEST_DIR = tempfile.mkdtemp()
os.environ["FIELDKIT_DB_URL"] = "sqlite:///" + os.path.join(TEST_DIR, "test.db")
os.environ["FIELDKIT_BACKUP_DIR"] = os.path.join(TEST_DIR, "backups")
os.environ["FIELDKIT_ADMIN_TOKEN"] = "test-admin-token"
