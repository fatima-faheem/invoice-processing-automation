
from fastapi import APIRouter, UploadFile, File, HTTPException

from app.services.file_storage import save_invoice_file


router = APIRouter(
    prefix="/invoices",
    tags=["Invoices"]
)


@router.post("/upload")
async def upload_invoice(file: UploadFile = File(...)):

    try:
        result = await save_invoice_file(file)

        return {
            "message": "Invoice uploaded successfully",
            **result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to save the uploaded file."
        )

    finally:
        await file.close()
