
import asyncio
import logging

from pathlib import Path

from google.genai import types
from pydantic import ValidationError

from app.schemas.invoice import InvoiceExtraction
from app.services.gemini_service import generate_invoice_response


logger = logging.getLogger(__name__)


MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg"
}


class InvoiceExtractionError(Exception):
    pass


class GeminiResponseError(InvoiceExtractionError):
    pass


class InvoiceDataValidationError(InvoiceExtractionError):
    pass


async def extract_invoice_data(
    client,
    file_path: str,
    file_type: str
) -> InvoiceExtraction:

    mime_type = MIME_TYPES.get(file_type.lower())

    if mime_type is None:
        raise InvoiceExtractionError(
            "Unsupported invoice file type."
        )

    file_bytes = await asyncio.to_thread(
        Path(file_path).read_bytes
    )

    if not file_bytes:
        raise InvoiceExtractionError(
            "Invoice file is empty."
        )

    response = await generate_invoice_response(
        client,
        file_bytes,
        mime_type
    )

    candidates = response.candidates or []

    if not candidates:
        prompt_feedback = response.prompt_feedback
        block_reason = (
            getattr(prompt_feedback, "block_reason", None)
            if prompt_feedback else None
        )

        logger.warning(
            "Gemini returned no candidates. Block reason: %s",
            block_reason
        )

        raise GeminiResponseError(
            "Gemini could not generate an invoice extraction response."
        )

    candidate = candidates[0]

    if candidate.finish_reason != types.FinishReason.STOP:
        logger.warning(
            "Gemini generation ended with reason: %s",
            candidate.finish_reason
        )

        raise GeminiResponseError(
            "Gemini returned an incomplete or blocked response."
        )

    response_text = response.text

    if not response_text or not response_text.strip():
        raise GeminiResponseError(
            "Gemini returned an empty response."
        )

    try:
        invoice = InvoiceExtraction.model_validate_json(
            response_text
        )

    except ValidationError as error:
        logger.exception(
            "Gemini response failed invoice schema validation."
        )

        raise InvoiceDataValidationError(
            "Gemini returned invoice data that does not match our schema."
        ) from error

    return invoice

