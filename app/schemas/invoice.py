
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class VendorExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None


class InvoiceDetailsExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str | None = None
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    total_amount: Decimal | None = None


class InvoiceItemExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = None
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None


class InvoiceExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor: VendorExtraction = Field(default_factory=VendorExtraction)
    invoice: InvoiceDetailsExtraction = Field(
        default_factory=InvoiceDetailsExtraction
    )
    items: list[InvoiceItemExtraction] = Field(default_factory=list)
