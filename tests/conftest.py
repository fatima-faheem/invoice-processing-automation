
import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
import pytest_asyncio
from dotenv import load_dotenv
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

# Load test environment before importing the application
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env.test", override=True)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL is missing from .env.test")

database_name = urlparse(TEST_DATABASE_URL).path.lstrip("/")

if database_name != "invoice_test_db":
    raise RuntimeError(
        "Tests must use the invoice_test_db database. "
        "Refusing to run against another database."
    )

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app.main import app
from app.services import file_storage


# Application lifecycle and HTTP client
@pytest_asyncio.fixture(
    scope="session",
    loop_scope="session"
)
async def client():
    async with LifespanManager(app) as manager:
        transport = ASGITransport(app=manager.app)

        async with AsyncClient(
            transport=transport,
            base_url="http://test"
        ) as test_client:
            yield test_client


# Database cleanup
@pytest_asyncio.fixture(loop_scope="session")
async def clean_db(client):
    await app.state.pool.execute(
        "TRUNCATE TABLE invoices RESTART IDENTITY"
    )


@pytest_asyncio.fixture(loop_scope="session")
async def db_connection(client, clean_db):
    async with app.state.pool.acquire() as connection:
        yield connection


# Temporary upload directory
@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    directory = tmp_path / "uploads"
    monkeypatch.setattr(file_storage, "UPLOAD_DIR", directory)
    return directory


# Sample invoice files
@pytest.fixture
def pdf_bytes():
    return b"%PDF-1.4\n" + b"fake pdf content" * 10


@pytest.fixture

def png_bytes():
    return b"\x89PNG\r\n\x1a\n" + b"fake png content" * 10


@pytest.fixture
def jpg_bytes():
    return b"\xff\xd8\xff\xe0" + b"fake jpg content" * 10
