from datetime import date
from decimal import Decimal

from backend.schemas.documents import (
    PurchaseOrderExtraction,
)
from backend.services.order_validation import (
    validate_purchase_order,
)


def make_extraction(
    total="45000",
    line_total="45000",
    quantity="10",
    unit_price="4500",
):
    return PurchaseOrderExtraction(
        customer_name="Hamza Footwear",
        customer_po_number="HF-PO-1001",
        po_date=date(2026, 12, 15),
        currency="PKR",
        total_amount=Decimal(total) if total is not None else None,
        line_items=[
            {
                "product_name": "Men's Sports Shoes",
                "quantity": Decimal(quantity) if quantity is not None else None,
                "unit_price": Decimal(unit_price) if unit_price is not None else None,
                "line_total": Decimal(line_total) if line_total is not None else None,
            }
        ],
        confidence=0.98,
        warnings=[],
    )

def make_matching_results():
    return {
        "customer": {
            "status": "matched",
            "matched_customer": {
                "name": "CUST-001",
                "customer_name": "Hamza Footwear",
            },
        },
        "line_items": [
            {
                "status": "matched",
                "selling_prices": [
                    {
                        "price_list_rate": 4500,
                        "currency": "PKR",
                        "valid_from": None,
                        "valid_upto": None,
                    }
                ],
                "warehouse_stock": [
                    {
                        "actual_qty": 100,
                        "reserved_qty": 0,
                    }
                ],
            }
        ],
    }


def test_valid_purchase_order_passes():
    result = validate_purchase_order(
        make_extraction(),
        make_matching_results(),
    )

    assert result["status"] == "passed"


def test_incorrect_line_total_fails():
    result = validate_purchase_order(
        make_extraction(
            total="45000",
            line_total="44000",
        ),
        make_matching_results(),
    )

    assert result["status"] == "failed"


def test_incorrect_grand_total_fails():
    result = validate_purchase_order(
        make_extraction(
            total="46000",
            line_total="45000",
        ),
        make_matching_results(),
    )

    assert result["status"] == "failed"


def test_zero_quantity_fails():
    result = validate_purchase_order(
        make_extraction(quantity="0"),
        make_matching_results(),
    )

    assert result["status"] == "failed"


def test_duplicate_po_requires_review():
    result = validate_purchase_order(
        make_extraction(),
        make_matching_results(),
        duplicate_po=True,
    )

    assert result["status"] == "review_required"


def test_unmatched_customer_requires_review():
    matching = make_matching_results()
    matching["customer"]["status"] = "unmatched"

    result = validate_purchase_order(
        make_extraction(),
        matching,
    )

    assert result["status"] == "review_required"


def test_price_difference_requires_review():
    matching = make_matching_results()
    matching["line_items"][0]["selling_prices"][0][
        "price_list_rate"
    ] = 4000

    result = validate_purchase_order(
        make_extraction(),
        matching,
    )

    assert result["status"] == "review_required"


def test_stock_shortage_requires_review():
    matching = make_matching_results()
    matching["line_items"][0]["warehouse_stock"][0][
        "actual_qty"
    ] = 5

    result = validate_purchase_order(
        make_extraction(),
        matching,
    )

    assert result["status"] == "review_required"


def test_missing_unit_price_requires_review():
    result = validate_purchase_order(
        make_extraction(unit_price=None, line_total=None),
        make_matching_results(),
    )

    assert result["status"] == "review_required"
