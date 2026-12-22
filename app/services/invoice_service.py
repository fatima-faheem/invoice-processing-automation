
import logging
import asyncpg

from fastapi import UploadFile

from app.services.file_storage import (
    save_invoice_file,
    delete_invoice_file
)
from app.services.extraction_service import extract_invoice_data


logger = logging.getLogger(__name__)


# Upload invoice and save metadata
async def process_invoice_upload(
    file: UploadFile,
    connection: asyncpg.Connection,
    gemini_client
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
            RETURNING id, upload_status, created_at
            """,
            file.filename or "unknown",
            result["stored_filename"],
            result["file_path"],
            result["file_size"],
            result["file_type"]
        )

    except Exception:
        # Clean up file if metadata insertion fails
        try:
            delete_invoice_file(result["file_path"])
        except OSError:
            logger.exception(
                "Failed to clean up uploaded invoice file."
            )

        raise

    invoice_id = invoice["id"]

    # Mark extraction as processing
    await connection.execute(
        """
        UPDATE invoices
        SET extraction_status = 'processing',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = $1
        """,
        invoice_id
    )

    # Extract invoice data
    try:
        extracted_data = await extract_invoice_data(
            gemini_client,
            result["file_path"],
            result["file_type"]
        )

    except Exception:
        logger.exception(
            "Invoice extraction failed for invoice ID %s.",
            invoice_id
        )

        # Mark extraction as failed
        try:
            await connection.execute(
                """
                UPDATE invoices
                SET extraction_status = 'failed',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = $1
                """,
                invoice_id
            )

        except Exception:
            logger.exception(
                "Failed to update extraction status for invoice ID %s.",
                invoice_id
            )

        raise

    # Save extracted data atomically
    try:
        async with connection.transaction():

            await connection.execute(
                """
                INSERT INTO invoice_details (
                    invoice_id,
                    vendor_name,
                    vendor_tax_id,
                    vendor_email,
                    vendor_phone,
                    vendor_address,
                    invoice_number,
                    invoice_date,
                    due_date,
                    currency,
                    subtotal,
                    tax_amount,
                    total_amount
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7,
                    $8, $9, $10, $11, $12, $13
                )
                """,
                invoice_id,
                extracted_data.vendor.name,
                extracted_data.vendor.tax_id,
                extracted_data.vendor.email,
                extracted_data.vendor.phone,
                extracted_data.vendor.address,
                extracted_data.invoice.invoice_number,
                extracted_data.invoice.invoice_date,
                extracted_data.invoice.due_date,
                extracted_data.invoice.currency,
                extracted_data.invoice.subtotal,
                extracted_data.invoice.tax_amount,
                extracted_data.invoice.total_amount
            )

            # Insert invoice line items
            if extracted_data.items:
                await connection.executemany(
                    """
                    INSERT INTO invoice_items (
                        invoice_id,
                        description,
                        quantity,
                        unit_price,
                        line_total
                    )
                    VALUES ($1, $2, $3, $4, $5)
                    """,
                    [
                        (
                            invoice_id,
                            item.description,
                            item.quantity,
                            item.unit_price,
                            item.line_total
                        )
                        for item in extracted_data.items
                    ]
                )

            # Mark extraction workflow as completed
            await connection.execute(
                """
                UPDATE invoices
                SET extraction_status = 'completed',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = $1
                """,
                invoice_id
            )

    except Exception:
        logger.exception(
            "Failed to persist extracted data for invoice ID %s.",
            invoice_id
        )
        raise

    return {
        "message": "Invoice uploaded and processed successfully",
        "invoice_id": invoice_id,
        "original_filename": file.filename or "unknown",
        "upload_status": invoice["upload_status"],
        "extraction_status": "completed",
        "extracted_data": extracted_data.model_dump(mode="json")
    }
