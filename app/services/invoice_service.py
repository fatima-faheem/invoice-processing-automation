
import logging
import asyncpg
from fastapi import UploadFile

from app.services.file_storage import (
    save_invoice_file,
    delete_invoice_file
)

logger = logging.getLogger(__name__)


# Upload invoice and save metadata
async def process_invoice_upload(
    file: UploadFile,
    connection: asyncpg.Connection
):
    # Save original file
    result = await save_invoice_file(file)

    try:
        # Insert invoice metadata
        invoice = await connection.fetchrow(
            """
            INSERT INTO invoices (
                original_filename,
                stored_filename,
                file_path,
                file_size,
                file_type
            )
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, status, created_at
            """,
            file.filename or "unknown",
            result["stored_filename"],
            result["file_path"],
            result["file_size"],
            result["file_type"]
        )

        # Return invoice information
        return {
            "message": "Invoice uploaded successfully",
            "invoice_id": invoice["id"],
            "original_filename": file.filename,
            "status": invoice["status"],
            "created_at": invoice["created_at"]
        }

    except Exception:
        # Clean up file if database insertion fails
        try:
            delete_invoice_file(result["file_path"])
        except OSError:
            logger.exception("Failed to clean up uploaded invoice file")

        raise
