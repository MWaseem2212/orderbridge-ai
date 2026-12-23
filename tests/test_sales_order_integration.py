from backend.models.user import User  # Register User model for SQLAlchemy relationships
from datetime import date
from decimal import Decimal

import httpx
import pytest

from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
)
from backend.services.sales_order import (
    SalesOrderPreparationError,
    build_sales_order_payload,
)


def make_order():
    return Order(
        id=1,
        customer_name="Hamza Footwear",
        customer_po_number="HF-PO-1001",
        po_date=date(2026, 12, 20),
        delivery_date=date(2026, 12, 21),
        currency="PKR",
        total_amount=Decimal("45000.00"),
        status="draft",
        created_by_id=1,
    )


def make_document():
    return OrderDocument(
        id=1,
        order_id=1,
        uploaded_by_id=1,
        original_filename="purchase_order.pdf",
        storage_key="test-document",
        sha256="a" * 64,
        file_size_bytes=100,
        extraction_status="extracted",
        extracted_data={
            "customer_name": "Hamza Footwear",
            "customer_po_number": "HF-PO-1001",
            "po_date": "2026-12-20",
            "currency": "PKR",
            "total_amount": "45000.00",
            "line_items": [
                {
                    "product_name": "Sports Shoes",
                    "quantity": "10",
                    "unit_price": "4500",
                    "line_total": "45000",
                }
            ],
            "confidence": 0.95,
            "warnings": [],
        },
        matching_status="completed",
        matching_results={
            "customer": {
                "status": "matched",
                "matched_customer": {
                    "name": "CUST-0001",
                },
            },
            "line_items": [
                {
                    "status": "matched",
                    "matched_item": {
                        "name": "ITEM-0001",
                        "stock_uom": "Nos",
                    },
                    "selling_prices": [
                        {
                            "price_list": "Standard Selling",
                            "price_list_rate": 4500,
                            "currency": "PKR",
                        }
                    ],
                    "warehouse_stock": [],
                }
            ],
        },
        validation_status="passed",
        validation_results={"status": "passed"},
    )


def test_build_sales_order_payload():
    order = make_order()
    document = make_document()

    payload = build_sales_order_payload(order, document)

    assert payload["doctype"] == "Sales Order"
    assert payload["customer"] == "CUST-0001"
    assert payload["po_no"] == "HF-PO-1001"
    assert payload["delivery_date"] == "2026-12-21"
    assert payload["currency"] == "PKR"
    assert payload["docstatus"] == 0

    assert payload["items"] == [
        {
            "item_code": "ITEM-0001",
            "qty": 10.0,
            "rate": 4500.0,
            "warehouse": payload["set_warehouse"],
            "uom": "Nos",
        }
    ]


def test_sales_order_requires_passed_validation():
    order = make_order()
    document = make_document()

    document.validation_status = "review_required"

    with pytest.raises(SalesOrderPreparationError):
        build_sales_order_payload(order, document)


def test_sales_order_requires_completed_matching():
    order = make_order()
    document = make_document()

    document.matching_status = "review_required"

    with pytest.raises(SalesOrderPreparationError):
        build_sales_order_payload(order, document)


def test_sales_order_rejects_unmatched_product():
    order = make_order()
    document = make_document()

    document.matching_results["line_items"][0]["status"] = (
        "review_required"
    )

    with pytest.raises(SalesOrderPreparationError):
        build_sales_order_payload(order, document)


def test_sales_order_rejects_cancelled_order():
    order = make_order()
    order.status = "cancelled"

    document = make_document()

    with pytest.raises(SalesOrderPreparationError):
        build_sales_order_payload(order, document)


def test_erpnext_client_creates_document():
    def handler(request):
        assert request.method == "POST"
        assert request.url.path.endswith("/document/Sales Order")

        return httpx.Response(
            200,
            json={
                "data": {
                    "name": "SAL-ORD-0001",
                }
            },
        )

    transport = httpx.MockTransport(handler)

    from backend.core.config import settings

    original_values = (
        settings.erpnext_base_url,
        settings.erpnext_api_key,
        settings.erpnext_api_secret,
    )

    settings.erpnext_base_url = "https://erp.example.com"
    settings.erpnext_api_key = "test-key"
    settings.erpnext_api_secret = "test-secret"

    try:
        with ERPNextClient(transport=transport) as client:
            result = client.create_document(
                "Sales Order",
                {"doctype": "Sales Order", "docstatus": 0},
            )

        assert result["name"] == "SAL-ORD-0001"

    finally:
        (
            settings.erpnext_base_url,
            settings.erpnext_api_key,
            settings.erpnext_api_secret,
        ) = original_values


def test_erpnext_client_reports_http_error():
    def handler(request):
        return httpx.Response(
            403,
            json={"exception": "Permission denied"},
        )

    transport = httpx.MockTransport(handler)

    from backend.core.config import settings

    original_values = (
        settings.erpnext_base_url,
        settings.erpnext_api_key,
        settings.erpnext_api_secret,
    )

    settings.erpnext_base_url = "https://erp.example.com"
    settings.erpnext_api_key = "test-key"
    settings.erpnext_api_secret = "test-secret"

    try:
        with ERPNextClient(transport=transport) as client:
            with pytest.raises(ERPNextAPIError) as error:
                client.create_document(
                    "Sales Order",
                    {"doctype": "Sales Order"},
                )

        assert error.value.status_code == 403

    finally:
        (
            settings.erpnext_base_url,
            settings.erpnext_api_key,
            settings.erpnext_api_secret,
        ) = original_values

