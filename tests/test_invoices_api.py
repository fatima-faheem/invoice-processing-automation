from app.services import file_storage


# --------------------------- health ----------------------------------------
async def test_health_check(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "message": "Invoice API is working",
    }


# --------------------------- upload: success -------------------------------
async def test_upload_pdf_success(client, db_connection, upload_dir, pdf_bytes):
    response = await client.post(
        "/invoices/upload",
        files={"file": ("invoice.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Invoice uploaded successfully"
    assert data["invoice_id"] == 1
    assert data["original_filename"] == "invoice.pdf"
    assert data["status"] == "uploaded"
    assert "created_at" in data

    # DB row is correct
    row = await db_connection.fetchrow("SELECT * FROM invoices WHERE id = $1", data["invoice_id"])
    assert row["original_filename"] == "invoice.pdf"
    assert row["file_type"] == ".pdf"
    assert row["file_size"] == len(pdf_bytes)
    assert row["status"] == "uploaded"
    assert row["stored_filename"].endswith(".pdf")

    # File is on disk with the right content
    saved = upload_dir / row["stored_filename"]
    assert saved.exists()
    assert saved.read_bytes() == pdf_bytes
    assert row["file_path"] == str(saved)


async def test_upload_png_success(client, db_connection, png_bytes):
    response = await client.post(
        "/invoices/upload",
        files={"file": ("scan.png", png_bytes, "image/png")},
    )

    assert response.status_code == 200
    row = await db_connection.fetchrow("SELECT file_type FROM invoices")
    assert row["file_type"] == ".png"


async def test_upload_jpeg_success(client, db_connection, jpg_bytes):
    response = await client.post(
        "/invoices/upload",
        files={"file": ("photo.jpg", jpg_bytes, "image/jpeg")},
    )

    assert response.status_code == 200
    row = await db_connection.fetchrow("SELECT file_type FROM invoices")
    assert row["file_type"] == ".jpg"


async def test_upload_multiple_invoices_get_unique_ids_and_files(
    client, db_connection, upload_dir, pdf_bytes
):
    first = await client.post(
        "/invoices/upload", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}
    )
    second = await client.post(
        "/invoices/upload", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}
    )

    assert first.json()["invoice_id"] != second.json()["invoice_id"]
    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 2
    assert len(list(upload_dir.iterdir())) == 2


# --------------------------- upload: rejections ----------------------------
async def test_upload_text_file_rejected(client, db_connection, upload_dir):
    response = await client.post(
        "/invoices/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF, PNG and JPEG files are allowed."
    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 0


async def test_upload_fake_pdf_extension_rejected(client, db_connection):
    """A .pdf name with non-PDF content must be rejected (content is checked, not the name)."""
    response = await client.post(
        "/invoices/upload",
        files={"file": ("fake.pdf", b"this is not a pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 0


async def test_upload_empty_file_rejected(client, db_connection):
    response = await client.post(
        "/invoices/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 0


async def test_upload_too_large_rejected(client, db_connection, upload_dir, monkeypatch, pdf_bytes):
    monkeypatch.setattr(file_storage, "MAX_FILE_SIZE", 100)
    monkeypatch.setattr(file_storage, "CHUNK_SIZE", 50)

    response = await client.post(
        "/invoices/upload",
        files={"file": ("big.pdf", pdf_bytes + b"x" * 500, "application/pdf")},
    )

    assert response.status_code == 400
    assert "10 MB" in response.json()["detail"]
    assert await db_connection.fetchval("SELECT COUNT(*) FROM invoices") == 0
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []


async def test_upload_without_file_returns_422(client):
    response = await client.post("/invoices/upload")

    assert response.status_code == 422
