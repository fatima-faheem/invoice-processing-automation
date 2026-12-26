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
from app.core.gemini import get_gemini_client
from app.services import file_storage, invoice_service
from app.schemas.invoice import InvoiceExtraction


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
@pytest_asyncio.fixture
async def clean_db(client):
    await app.state.pool.execute(
        "TRUNCATE TABLE invoices RESTART IDENTITY CASCADE"
    )


@pytest_asyncio.fixture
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


# Predictable extracted invoice data
@pytest.fixture
def extracted_invoice():
    return InvoiceExtraction.model_validate({
        "vendor": {
            "name": "ABC Supplies",
            "tax_id": "12345",
            "email": "billing@abc.com",
            "phone": "03001234567",
            "address": "Lahore, Pakistan"
        },
        "invoice": {
            "invoice_number": "INV-001",
            "invoice_date": "2026-12-20",
            "due_date": "2027-01-20",
            "currency": "PKR",
            "subtotal": "15000.00",
            "tax_amount": "2700.00",
            "total_amount": "17700.00"
        },
        "items": [
            {
                "description": "Office chairs",
                "quantity": "5",
                "unit_price": "3000.00",
                "line_total": "15000.00"
            }
        ]
    })


# Replace the extraction operation with a predictable test double
@pytest.fixture
def mock_invoice_extraction(monkeypatch, extracted_invoice):
    async def fake_extract_invoice_data(
        gemini_client,
        file_path,
        file_type
    ):
        return extracted_invoice

    monkeypatch.setattr(
        invoice_service,
        "extract_invoice_data",
        fake_extract_invoice_data
    )

    return fake_extract_invoice_data


# Provide a fake Gemini dependency for API tests
@pytest.fixture
def gemini_client_override():
    app.dependency_overrides[get_gemini_client] = lambda: object()

    yield

    app.dependency_overrides.pop(get_gemini_client, None)
