
import asyncpg

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.database import get_db_connection
from app.services.invoice_service import process_invoice_upload

router = APIRouter(
    prefix="/invoices",
    tags=["Invoices"]
)


# Upload invoice
@router.post("/upload")
async def upload_invoice(
    file: UploadFile = File(...),
    connection: asyncpg.Connection = Depends(get_db_connection)
):
    try:
        # Process invoice
        return await process_invoice_upload(file, connection)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:
        # Close temporary upload file
        await file.close()
