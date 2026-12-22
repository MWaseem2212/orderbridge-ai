from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ExtractedLineItem(BaseModel):
    product_name: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    line_total: Decimal | None


class PurchaseOrderExtraction(BaseModel):
    customer_name: str | None

    customer_po_number: str | None

    po_date: date | None

    currency: str | None

    total_amount: Decimal | None

    line_items: list[ExtractedLineItem]

    confidence: float = Field(
        ge=0,
        le=1,
    )

    warnings: list[str]


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    original_filename: str
    file_size_bytes: int
    sha256: str
    extraction_status: str
    extracted_data: dict | None
    created_at: datetime
    matching_status: str
    matching_results: dict | None
    validation_status: str
    validation_results: dict | None
