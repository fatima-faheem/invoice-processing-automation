from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


MAX_FILE_SIZE = 10 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"


def detect_file_type(content: bytes) -> str | None:

    if content.startswith(b"%PDF-"):
        return ".pdf"

    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"

    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"

    return None


async def save_invoice_file(file: UploadFile) -> dict:

    # Read only the first 8 bytes to identify the file.
    header = await file.read(8)

    extension = detect_file_type(header)

    if extension is None:
        raise ValueError("Only PDF, PNG and JPEG files are allowed.")

    # Move back to the beginning of the file.
    await file.seek(0)

    # Generate a unique filename.
    stored_filename = f"{uuid4().hex}{extension}"

    # Create uploads directory if it doesn't exist.
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    file_path = UPLOAD_DIR / stored_filename

    total_size = 0

    try:
        # Open destination file for binary writing.
        with file_path.open("wb") as destination:

            while True:
                # Read one chunk at a time.
                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise ValueError(
                        "File size cannot exceed 10 MB."
                    )

                # Write current chunk to disk.
                destination.write(chunk)

    except Exception:
        # Remove incomplete file if anything goes wrong.
        file_path.unlink(missing_ok=True)
        raise

    return {
        "stored_filename": stored_filename,
        "file_path": str(file_path),
        "file_size": total_size,
        "file_type": extension
    }

# Delete stored invoice file
def delete_invoice_file(file_path: str) -> None:
    Path(file_path).unlink(missing_ok=True)