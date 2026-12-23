from datetime import date
from decimal import Decimal, InvalidOperation

from backend.core.config import settings
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.schemas.documents import PurchaseOrderExtraction


class SalesOrderPreparationError(Exception):
    pass


def _decimal_value(value, field_name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise SalesOrderPreparationError(
            f"Invalid {field_name} in purchase order."
        ) from exc

    if not result.is_finite() or result <= 0:
        raise SalesOrderPreparationError(
            f"{field_name} must be greater than zero."
        )

    return result


def build_sales_order_payload(
    order: Order,
    document: OrderDocument,
) -> dict:

    if order.status != "draft":
        raise SalesOrderPreparationError(
            "Only draft orders can create ERPNext Sales Orders."
        )

    if document.validation_status != "passed":
        raise SalesOrderPreparationError(
            "Purchase order validation must pass before creation."
        )

    if document.matching_status != "completed":
        raise SalesOrderPreparationError(
            "Product matching must be completed before creation."
        )

    if not document.extracted_data or not document.matching_results:
        raise SalesOrderPreparationError(
            "Purchase order extraction or matching data is unavailable."
        )

    try:
        extracted = PurchaseOrderExtraction.model_validate(
            document.extracted_data
        )
    except Exception as exc:
        raise SalesOrderPreparationError(
            "Stored purchase order extraction data is invalid."
        ) from exc

    matching = document.matching_results

    if not isinstance(matching, dict):
        raise SalesOrderPreparationError(
            "Stored product matching data is invalid."
        )

    # A manually created and persisted ERPNext Customer takes priority.
    # Existing matched-customer orders remain backward compatible.
    customer_code = order.erpnext_customer_id

    if not customer_code:
        customer_result = matching.get("customer")

        if not isinstance(customer_result, dict):
            raise SalesOrderPreparationError(
                "Create or match an ERPNext customer before approval."
            )

        if customer_result.get("status") != "matched":
            raise SalesOrderPreparationError(
                "Customer matching requires review."
            )

        matched_customer = customer_result.get("matched_customer")

        if not isinstance(matched_customer, dict):
            raise SalesOrderPreparationError(
                "Matched ERPNext customer reference is invalid."
            )

        customer_code = matched_customer.get("name")

        if not isinstance(customer_code, str) or not customer_code.strip():
            raise SalesOrderPreparationError(
                "Matched ERPNext customer code is missing."
            )

    matched_lines = matching.get("line_items")

    if (
        not isinstance(matched_lines, list)
        or len(matched_lines) != len(extracted.line_items)
        or not matched_lines
    ):
        raise SalesOrderPreparationError(
            "Matched product lines are incomplete."
        )

    items = []

    for extracted_line, matched_line in zip(
        extracted.line_items,
        matched_lines,
        strict=True,
    ):
        if not isinstance(matched_line, dict):
            raise SalesOrderPreparationError(
                "Invalid product matching result."
            )

        if matched_line.get("status") != "matched":
            raise SalesOrderPreparationError(
                "Every product must be matched before creation."
            )

        matched_item = matched_line.get("matched_item")

        if not isinstance(matched_item, dict):
            raise SalesOrderPreparationError(
                "Matched ERPNext item is unavailable."
            )

        item_code = matched_item.get("name")

        if not isinstance(item_code, str) or not item_code.strip():
            raise SalesOrderPreparationError(
                "Matched ERPNext item code is missing."
            )

        quantity = _decimal_value(
            extracted_line.quantity,
            "quantity",
        )

        rate = _decimal_value(
            extracted_line.unit_price,
            "unit price",
        )

        item = {
            "item_code": item_code,
            "qty": float(quantity),
            "rate": float(rate),
            "warehouse": settings.erpnext_warehouse,
        }

        stock_uom = matched_item.get("stock_uom")

        if isinstance(stock_uom, str) and stock_uom.strip():
            item["uom"] = stock_uom

        items.append(item)

    if not extracted.currency:
        raise SalesOrderPreparationError(
            "Purchase order currency is missing."
        )

    if not extracted.customer_po_number:
        raise SalesOrderPreparationError(
            "Customer purchase order number is required."
        )

    transaction_date = order.po_date or extracted.po_date

    if transaction_date is None:
        raise SalesOrderPreparationError(
            "Purchase order date is required before Sales Order creation."
        )

    delivery_date = order.delivery_date or extracted.delivery_date

    if delivery_date is None:
        raise SalesOrderPreparationError(
            "Delivery date is required. Enter and save the delivery date before approval."
        )

    if delivery_date < transaction_date:
        raise SalesOrderPreparationError(
            "Delivery date cannot be earlier than the purchase order date."
        )

    return {
        "doctype": "Sales Order",
        "customer": customer_code,
        "transaction_date": transaction_date.isoformat(),
        "delivery_date": delivery_date.isoformat(),
        "po_no": extracted.customer_po_number,
        "currency": extracted.currency.upper(),
        "selling_price_list": settings.erpnext_price_list,
        "set_warehouse": settings.erpnext_warehouse,
        "docstatus": 0,
        "items": items,
    }
