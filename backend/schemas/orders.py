from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=150)

    customer_po_number: str | None = Field(
        default=None,
        max_length=100,
    )

    po_date: date | None = None

    currency: str = Field(
        default="PKR",
        min_length=3,
        max_length=3,
    )

    total_amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError("Customer name must contain at least 2 characters.")

        return value

    @field_validator("customer_po_number")
    @classmethod
    def normalize_po_number(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()

class OrderStatusUpdate(BaseModel):
    status: Literal["cancelled", "rejected"]

class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    customer_po_number: str | None
    po_date: date | None
    currency: str
    total_amount: Decimal | None
    status: str
    created_by_id: int
    created_at: datetime
    updated_at: datetime

class SalesOrderApprovalRequest(BaseModel):
    approved: Literal[True] = Field(
        description="Explicit human approval to create a Draft ERPNext Sales Order."
    )

class SalesOrderIntegrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int
    erpnext_sales_order_id: str | None
    sales_order_creation_status: str
    sales_order_approved_at: datetime | None
    sales_order_created_at: datetime | None
    sales_order_error: str | None
