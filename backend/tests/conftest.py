from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

SHARED_TEST_STORAGE = BACKEND_DIR / ".pytest_shared_storage"
if SHARED_TEST_STORAGE.exists():
    shutil.rmtree(SHARED_TEST_STORAGE, ignore_errors=True)

os.environ["STORAGE_DIR"] = str(SHARED_TEST_STORAGE)
os.environ["DATABASE_URL"] = f"sqlite:///{(SHARED_TEST_STORAGE / 'test_suite.db').as_posix()}"
os.environ["AI_PROVIDER"] = "none"
os.environ["AI_API_KEY"] = ""
os.environ["EMAIL_PROVIDER"] = "simulation"
os.environ["SMS_PROVIDER"] = "simulation"
os.environ["WHATSAPP_PROVIDER"] = "unconfigured"

from app.core.config import get_settings  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    shutil.rmtree(SHARED_TEST_STORAGE, ignore_errors=True)
