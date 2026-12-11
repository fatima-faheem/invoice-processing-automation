from io import BytesIO

import pytest
from fastapi import UploadFile

from app.services import file_storage
from app.services.file_storage import (
    delete_invoice_file,
    detect_file_type,
    save_invoice_file,
)


def make_upload(content: bytes, filename: str = "invoice.pdf") -> UploadFile:
    return UploadFile(file=BytesIO(content), filename=filename)


# --------------------------- detect_file_type ------------------------------
def test_detect_pdf(pdf_bytes):
    assert detect_file_type(pdf_bytes[:8]) == ".pdf"


def test_detect_png(png_bytes):
    assert detect_file_type(png_bytes[:8]) == ".png"


def test_detect_jpg(jpg_bytes):
    assert detect_file_type(jpg_bytes[:8]) == ".jpg"


@pytest.mark.parametrize(
    "content",
    [b"", b"hello world", b"GIF89a", b"PK\x03\x04", b"<html>"],
)
def test_detect_unknown_returns_none(content):
    assert detect_file_type(content) is None


# --------------------------- save_invoice_file -----------------------------
async def test_save_valid_file(upload_dir, pdf_bytes):
    result = await save_invoice_file(make_upload(pdf_bytes))

    saved = upload_dir / result["stored_filename"]
    assert saved.exists()
    assert saved.read_bytes() == pdf_bytes
    assert result["file_type"] == ".pdf"
    assert result["file_size"] == len(pdf_bytes)
    assert result["stored_filename"].endswith(".pdf")
    assert result["file_path"] == str(saved)


async def test_save_creates_upload_dir_if_missing(upload_dir, png_bytes):
    assert not upload_dir.exists()

    await save_invoice_file(make_upload(png_bytes, "scan.png"))

    assert upload_dir.exists()


async def test_save_generates_unique_names(upload_dir, pdf_bytes):
    first = await save_invoice_file(make_upload(pdf_bytes))
    second = await save_invoice_file(make_upload(pdf_bytes))

    assert first["stored_filename"] != second["stored_filename"]
    assert len(list(upload_dir.iterdir())) == 2


async def test_save_ignores_client_filename_extension(upload_dir, pdf_bytes):
    """File type comes from the content, not from the filename."""
    result = await save_invoice_file(make_upload(pdf_bytes, "evil.exe"))

    assert result["file_type"] == ".pdf"
    assert result["stored_filename"].endswith(".pdf")


async def test_save_rejects_invalid_type(upload_dir):
    with pytest.raises(ValueError, match="Only PDF, PNG and JPEG"):
        await save_invoice_file(make_upload(b"just some text", "notes.pdf"))

    # nothing should be written
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


async def test_save_rejects_empty_file(upload_dir):
    with pytest.raises(ValueError):
        await save_invoice_file(make_upload(b"", "empty.pdf"))


async def test_save_rejects_too_large_and_cleans_up(upload_dir, monkeypatch, pdf_bytes):
    monkeypatch.setattr(file_storage, "MAX_FILE_SIZE", 100)
    monkeypatch.setattr(file_storage, "CHUNK_SIZE", 50)

    too_big = pdf_bytes + b"x" * 500

    with pytest.raises(ValueError, match="10 MB"):
        await save_invoice_file(make_upload(too_big))

    # partial file must have been removed
    assert list(upload_dir.iterdir()) == []


async def test_save_allows_file_exactly_at_limit(upload_dir, monkeypatch):
    monkeypatch.setattr(file_storage, "MAX_FILE_SIZE", 100)
    monkeypatch.setattr(file_storage, "CHUNK_SIZE", 40)

    content = b"%PDF-1.4\n" + b"x" * (100 - 9)
    assert len(content) == 100

    result = await save_invoice_file(make_upload(content))

    assert result["file_size"] == 100


# --------------------------- delete_invoice_file ---------------------------
async def test_delete_existing_file(upload_dir, pdf_bytes):
    result = await save_invoice_file(make_upload(pdf_bytes))

    delete_invoice_file(result["file_path"])

    assert not (upload_dir / result["stored_filename"]).exists()


def test_delete_missing_file_does_not_raise(tmp_path):
    delete_invoice_file(str(tmp_path / "does-not-exist.pdf"))
