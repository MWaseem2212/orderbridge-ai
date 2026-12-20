from backend.services.product_matching import (
    match_customer,
    match_product_line,
)


CUSTOMERS = [
    {
        "name": "CUST-001",
        "customer_name": "Hamza Footwear",
        "disabled": 0,
    },
    {
        "name": "CUST-002",
        "customer_name": "Ali Traders",
        "disabled": 0,
    },
]


ITEMS = [
    {
        "name": "OBT-SHOE-001",
        "item_name": "Men's Sports Shoes",
        "is_sales_item": 1,
        "disabled": 0,
    },
    {
        "name": "OBT-SHOE-002",
        "item_name": "Women's Casual Shoes",
        "is_sales_item": 1,
        "disabled": 0,
    },
    {
        "name": "OBT-SHOE-003",
        "item_name": "Kids School Shoes",
        "is_sales_item": 1,
        "disabled": 0,
    },
]


def test_exact_customer_name_is_matched():

    result = match_customer(
        "Hamza Footwear",
        CUSTOMERS,
    )

    assert result["status"] == "matched"
    assert result["confidence"] == 1.0
    assert result["matched_customer"]["name"] == "CUST-001"


def test_unknown_customer_is_not_matched():

    result = match_customer(
        "Unknown Business XYZ",
        CUSTOMERS,
    )

    assert result["status"] in {
        "unmatched",
        "review_required",
    }


def test_exact_item_code_is_matched():

    result = match_product_line(
        "OBT-SHOE-001",
        ITEMS,
    )

    assert result["status"] == "matched"
    assert result["match_method"] == "exact_item_code"
    assert result["matched_item"]["name"] == "OBT-SHOE-001"


def test_exact_item_name_is_matched():

    result = match_product_line(
        "Men's Sports Shoes",
        ITEMS,
    )

    assert result["status"] == "matched"
    assert result["match_method"] == "exact_item_name"


def test_similar_product_name_requires_review():

    result = match_product_line(
        "Mens Sport Shoe",
        ITEMS,
    )

    assert result["status"] in {
        "review_required",
        "unmatched",
    }

    assert result["matched_item"] is None


def test_missing_product_name_is_unmatched():

    result = match_product_line(
        None,
        ITEMS,
    )

    assert result["status"] == "unmatched"
    assert result["matched_item"] is None