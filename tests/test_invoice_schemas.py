
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.invoice import InvoiceExtraction


def test_valid_invoice_extraction():
    data = {
        "vendor": {
            "name": "ABC Supplies",
            "tax_id": "12345"
        },
        "invoice": {
            "invoice_number": "INV-001",
            "invoice_date": "2026-12-17",
            "currency": "PKR",
            "total_amount": "15000.00"
        },
        "items": [
            {
                "description": "Office chairs",
                "quantity": "5",
                "unit_price": "3000.00",
                "line_total": "15000.00"
            }
        ]
    }

    result = InvoiceExtraction.model_validate(data)

    assert result.vendor.name == "ABC Supplies"
    assert result.invoice.invoice_date.year == 2026
    assert result.invoice.total_amount == Decimal("15000.00")
    assert len(result.items) == 1


def test_missing_optional_fields():
    result = InvoiceExtraction.model_validate({})

    assert result.vendor.name is None
    assert result.invoice.total_amount is None
    assert result.items == []


def test_unexpected_field_is_rejected():
    data = {
        "vendor": {
            "name": "ABC Supplies",
            "unexpected_field": "something"
        }
    }

    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(data)
