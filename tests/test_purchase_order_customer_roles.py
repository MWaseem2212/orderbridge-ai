from backend.services.purchase_order_extraction import (
    _extract_explicit_customer_name,
)


def test_customer_ship_to_is_used_not_vendor():
    text = """PURCHASE ORDER
CUSTOMER / SHIP TO
Royal Steps Footwear
Customer Type: Commercial
Contact Person: Ahmed Raza
Email: procurement@example.com
VENDOR
OrderBridge Trading
Lahore
"""
    assert _extract_explicit_customer_name(text) == "Royal Steps Footwear"


def test_vendor_without_buyer_section_is_not_customer():
    text = """PURCHASE ORDER
VENDOR
OrderBridge Trading
Lahore
"""
    assert _extract_explicit_customer_name(text) is None


def test_labelled_customer_name():
    text = """BUYER
Customer Name: Royal Steps Footwear
Email: procurement@example.com
SUPPLIER
OrderBridge Trading
"""
    assert _extract_explicit_customer_name(text) == "Royal Steps Footwear"


def test_customer_section_stops_at_items():
    text = """BILL TO
Royal Steps Footwear
Address: Lahore
ITEMS
OrderBridge Trading branded shoes
"""
    assert _extract_explicit_customer_name(text) == "Royal Steps Footwear"
