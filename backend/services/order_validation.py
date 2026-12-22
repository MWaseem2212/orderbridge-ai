from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def to_decimal(value):
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def to_date(value):
    if not value:
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def add_check(
    checks,
    code,
    result,
    message,
    line_number=None,
):
    check = {
        "code": code,
        "status": result,
        "message": message,
    }

    if line_number is not None:
        check["line_number"] = line_number

    checks.append(check)


def validate_purchase_order(
    extracted,
    matching_results,
    duplicate_po=False,
):
    checks = []

    failed = False
    review_required = False

    def record(code, result, message, line_number=None):
        nonlocal failed, review_required

        add_check(
            checks,
            code,
            result,
            message,
            line_number,
        )

        if result == "failed":
            failed = True

        elif result == "review_required":
            review_required = True

    # 1. Required purchase order fields

    required_fields = {
        "customer_name": extracted.customer_name,
        "customer_po_number": extracted.customer_po_number,
        "po_date": extracted.po_date,
        "currency": extracted.currency,
        "total_amount": extracted.total_amount,
    }

    missing_fields = [
        name
        for name, value in required_fields.items()
        if value is None or (
            isinstance(value, str) and not value.strip()
        )
    ]

    if missing_fields:
        record(
            "required_fields",
            "review_required",
            "Missing fields: " + ", ".join(missing_fields),
        )
    else:
        record(
            "required_fields",
            "passed",
            "Required purchase order fields are present.",
        )

    # 2. Currency format

    currency = (
        extracted.currency.strip().upper()
        if extracted.currency
        else None
    )

    if currency and (
        len(currency) != 3 or not currency.isalpha()
    ):
        record(
            "currency",
            "failed",
            "Currency must be a valid three-letter code.",
        )
    elif currency:
        record(
            "currency",
            "passed",
            "Currency format is valid.",
        )

    # 3. Customer matching

    customer = matching_results.get("customer", {})

    if customer.get("status") != "matched":
        record(
            "customer_match",
            "review_required",
            "Customer requires manual verification.",
        )
    else:
        record(
            "customer_match",
            "passed",
            "Customer is matched with ERPNext.",
        )

    # 4. Duplicate PO check

    if duplicate_po:
        record(
            "duplicate_po",
            "review_required",
            "This PO number already exists on another order.",
        )
    else:
        record(
            "duplicate_po",
            "passed",
            "No duplicate PO number found in local orders.",
        )

    # 5. Line item checks

    extracted_lines = extracted.line_items
    matched_lines = matching_results.get("line_items", [])

    if not extracted_lines:
        record(
            "line_items",
            "failed",
            "Purchase order has no line items.",
        )

    elif len(extracted_lines) != len(matched_lines):
        record(
            "matching_line_count",
            "review_required",
            "Extracted and matched line counts differ.",
        )

    calculated_total = Decimal("0")
    all_line_totals_available = True

    for index, line in enumerate(extracted_lines):

        line_number = index + 1

        quantity = to_decimal(line.quantity)
        unit_price = to_decimal(line.unit_price)
        line_total = to_decimal(line.line_total)

        matched = (
            matched_lines[index]
            if index < len(matched_lines)
            else {}
        )

        # Quantity

        if quantity is None:
            record(
                "quantity_missing",
                "review_required",
                "Quantity is missing or unavailable.",
                line_number,
            )

        elif quantity <= 0:
            record(
                "quantity_invalid",
                "failed",
                "Quantity must be greater than zero.",
                line_number,
            )

        else:
            record(
                "quantity",
                "passed",
                "Quantity is valid.",
                line_number,
            )

        # Unit price

        if unit_price is None:
            record(
                "unit_price_missing",
                "review_required",
                "Unit price is missing.",
                line_number,
            )

        elif unit_price < 0:
            record(
                "unit_price_invalid",
                "failed",
                "Unit price cannot be negative.",
                line_number,
            )

        else:
            record(
                "unit_price",
                "passed",
                "Unit price is valid.",
                line_number,
            )

        # Line total arithmetic

        if line_total is None:
            all_line_totals_available = False

            record(
                "line_total_missing",
                "review_required",
                "Line total is missing.",
                line_number,
            )

        else:
            calculated_total += line_total

            if quantity is not None and unit_price is not None:
                expected_total = quantity * unit_price

                if abs(expected_total - line_total) > Decimal("0.01"):
                    record(
                        "line_total_mismatch",
                        "failed",
                        "Quantity multiplied by unit price "
                        "does not equal the extracted line total.",
                        line_number,
                    )
                else:
                    record(
                        "line_total",
                        "passed",
                        "Line total calculation is correct.",
                        line_number,
                    )

        # ERPNext product matching

        if matched.get("status") != "matched":
            record(
                "product_match",
                "review_required",
                "Product requires manual verification.",
                line_number,
            )
        else:
            record(
                "product_match",
                "passed",
                "Product is matched with ERPNext.",
                line_number,
            )

        # ERPNext selling price

        if matched.get("status") == "matched" and unit_price is not None:

            po_date = to_date(extracted.po_date)
            applicable_prices = []

            for price in matched.get("selling_prices", []):

                if price.get("currency") != currency:
                    continue

                valid_from = to_date(price.get("valid_from"))
                valid_upto = to_date(price.get("valid_upto"))

                if po_date is None:
                    continue

                if valid_from and po_date < valid_from:
                    continue

                if valid_upto and po_date > valid_upto:
                    continue

                applicable_prices.append(price)

            if not applicable_prices:
                record(
                    "erp_price_unavailable",
                    "review_required",
                    "No applicable ERPNext selling price "
                    "was found for the PO date and currency.",
                    line_number,
                )

            else:
                erp_prices = {
                    to_decimal(price.get("price_list_rate"))
                    for price in applicable_prices
                }

                erp_prices.discard(None)

                if len(erp_prices) != 1:
                    record(
                        "erp_price_ambiguous",
                        "review_required",
                        "Multiple applicable ERPNext prices exist.",
                        line_number,
                    )

                else:
                    erp_price = next(iter(erp_prices))

                    if abs(unit_price - erp_price) > Decimal("0.01"):
                        record(
                            "erp_price_difference",
                            "review_required",
                            "Extracted price differs from ERPNext "
                            "selling price.",
                            line_number,
                        )
                    else:
                        record(
                            "erp_price",
                            "passed",
                            "Extracted price matches ERPNext.",
                            line_number,
                        )

        # ERPNext stock availability

        if matched.get("status") == "matched" and quantity is not None:

            stock_records = matched.get("warehouse_stock", [])

            if not stock_records:
                record(
                    "stock_unavailable",
                    "review_required",
                    "Warehouse stock information is unavailable.",
                    line_number,
                )

            else:
                stock = to_decimal(
                    stock_records[0].get("actual_qty")
                )

                reserved = to_decimal(
                    stock_records[0].get("reserved_qty")
                )

                if stock is None:
                    record(
                        "stock_unavailable",
                        "review_required",
                        "Warehouse quantity is unavailable.",
                        line_number,
                    )

                else:
                    available = stock - (reserved or Decimal("0"))

                    if available < quantity:
                        record(
                            "stock_shortage",
                            "review_required",
                            "Available warehouse stock is "
                            "less than the requested quantity.",
                            line_number,
                        )
                    else:
                        record(
                            "stock",
                            "passed",
                            "Requested quantity is available.",
                            line_number,
                        )

    # 6. Grand total

    total_amount = to_decimal(extracted.total_amount)

    if total_amount is None:
        record(
            "grand_total_missing",
            "review_required",
            "Purchase order grand total is missing.",
        )

    elif all_line_totals_available:

        if abs(calculated_total - total_amount) > Decimal("0.01"):
            record(
                "grand_total_mismatch",
                "failed",
                "Sum of line totals does not equal "
                "the purchase order grand total.",
            )
        else:
            record(
                "grand_total",
                "passed",
                "Purchase order grand total is correct.",
            )

    else:
        record(
            "grand_total_unverified",
            "review_required",
            "Grand total cannot be verified because "
            "one or more line totals are missing.",
        )

    # 7. Extraction warnings

    if extracted.warnings:
        record(
            "extraction_warnings",
            "review_required",
            "Extraction contains warnings.",
        )

    # 8. Final decision

    if failed:
        final_status = "failed"

    elif review_required:
        final_status = "review_required"

    else:
        final_status = "passed"

    return {
        "status": final_status,
        "checks": checks,
        "checked_at": datetime.now().astimezone().isoformat(),
    }
