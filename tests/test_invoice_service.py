from io import BytesIO

import pytest
from fastapi import UploadFile

from app.services import invoice_service
from app.services.invoice_service import process_invoice_upload


def make_upload(content: bytes, filename: str = "invoice.pdf") -> UploadFile:
    return UploadFile(file=BytesIO(content), filename=filename)


class FailingConnection:
    """Fake connection whose insert always fails, to test the cleanup path."""

    async def fetchrow(self, *args, **kwargs):
        raise RuntimeError("database exploded")


async def test_process_upload_returns_expected_payload(db_connection, pdf_bytes):
    result = await process_invoice_upload(make_upload(pdf_bytes, "march.pdf"), db_connection)

    assert result["message"] == "Invoice uploaded successfully"
    assert result["invoice_id"] == 1
    assert result["original_filename"] == "march.pdf"
    assert result["status"] == "uploaded"
    assert result["created_at"] is not None


async def test_process_upload_default_status_comes_from_db(db_connection, pdf_bytes):

    result = await process_invoice_upload(
    make_upload(pdf_bytes),
    db_connection
)
    status = await db_connection.fetchval(
        "SELECT status FROM invoices WHERE id = $1",
        result["invoice_id"]
    )

    assert status == "uploaded"


async def test_process_upload_missing_filename_stored_as_unknown(db_connection, pdf_bytes):
    upload = UploadFile(file=BytesIO(pdf_bytes), filename=None)

    await process_invoice_upload(upload, db_connection)

    name = await db_connection.fetchval("SELECT original_filename FROM invoices")
    assert name == "unknown"


async def test_process_upload_invalid_file_does_not_touch_db(db_connection):
    with pytest.raises(ValueError):
        await process_invoice_upload(make_upload(b"not a valid file"), db_connection)

    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 0


async def test_db_failure_deletes_saved_file(upload_dir, pdf_bytes):
    with pytest.raises(RuntimeError, match="database exploded"):
        await process_invoice_upload(make_upload(pdf_bytes), FailingConnection())

    # the file saved before the failed insert must be cleaned up
    assert list(upload_dir.iterdir()) == []


async def test_cleanup_failure_does_not_hide_original_error(monkeypatch, pdf_bytes):
    def broken_delete(path):
        raise OSError("disk problem")

    monkeypatch.setattr(invoice_service, "delete_invoice_file", broken_delete)

    # the original DB error must still be the one that surfaces
    with pytest.raises(RuntimeError, match="database exploded"):
        await process_invoice_upload(make_upload(pdf_bytes), FailingConnection())
