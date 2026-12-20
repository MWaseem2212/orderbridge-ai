from rapidfuzz import fuzz, process


def normalize_text(value: str | None) -> str:

    if not value:
        return ""

    return " ".join(value.casefold().split())


def match_customer(
    extracted_name: str | None,
    customers: list[dict],
) -> dict:

    if not extracted_name:
        return {
            "status": "not_provided",
            "confidence": 0.0,
            "matched_customer": None,
            "candidates": [],
        }

    active_customers = [
        customer for customer in customers
        if not customer.get("disabled")
    ]

    query = normalize_text(extracted_name)

    exact_matches = [
        customer for customer in active_customers
        if query in {
            normalize_text(customer.get("customer_name")),
            normalize_text(customer.get("name")),
        }
    ]

    if len(exact_matches) == 1:
        customer = exact_matches[0]

        return {
            "status": "matched",
            "confidence": 1.0,
            "matched_customer": customer,
            "candidates": [customer],
        }

    names = [
        customer.get("customer_name") or customer.get("name")
        for customer in active_customers
    ]

    matches = process.extract(
        extracted_name,
        names,
        scorer=fuzz.WRatio,
        limit=3,
    )

    candidates = [
        {
            "customer": active_customers[index],
            "score": round(score / 100, 4),
        }
        for _, score, index in matches
    ]

    if exact_matches or (
        candidates and candidates[0]["score"] >= 0.75
    ):
        return {
            "status": "review_required",
            "confidence": (
                candidates[0]["score"] if candidates else 1.0
            ),
            "matched_customer": None,
            "candidates": candidates,
        }

    return {
        "status": "unmatched",
        "confidence": (
            candidates[0]["score"] if candidates else 0.0
        ),
        "matched_customer": None,
        "candidates": candidates,
    }


def match_product_line(
    product_name: str | None,
    items: list[dict],
) -> dict:

    if not product_name:
        return {
            "status": "unmatched",
            "confidence": 0.0,
            "match_method": "none",
            "matched_item": None,
            "candidates": [],
        }

    active_items = [
        item for item in items
        if not item.get("disabled")
        and item.get("is_sales_item")
    ]

    query = normalize_text(product_name)

    code_matches = [
        item for item in active_items
        if query == normalize_text(item.get("name"))
    ]

    if len(code_matches) == 1:
        return {
            "status": "matched",
            "confidence": 1.0,
            "match_method": "exact_item_code",
            "matched_item": code_matches[0],
            "candidates": [code_matches[0]],
        }

    name_matches = [
        item for item in active_items
        if query == normalize_text(item.get("item_name"))
    ]

    if len(name_matches) == 1:
        return {
            "status": "matched",
            "confidence": 1.0,
            "match_method": "exact_item_name",
            "matched_item": name_matches[0],
            "candidates": [name_matches[0]],
        }

    names = [
        item.get("item_name") or item.get("name")
        for item in active_items
    ]

    matches = process.extract(
        product_name,
        names,
        scorer=fuzz.WRatio,
        limit=3,
    )

    candidates = [
        {
            "item": active_items[index],
            "confidence": round(score / 100, 4),
        }
        for _, score, index in matches
    ]

    if code_matches or name_matches:
        return {
            "status": "review_required",
            "confidence": 1.0,
            "match_method": "ambiguous_exact_name",
            "matched_item": None,
            "candidates": candidates,
        }

    if candidates and candidates[0]["confidence"] >= 0.75:
        return {
            "status": "review_required",
            "confidence": candidates[0]["confidence"],
            "match_method": "fuzzy_name",
            "matched_item": None,
            "candidates": candidates,
        }

    return {
        "status": "unmatched",
        "confidence": (
            candidates[0]["confidence"] if candidates else 0.0
        ),
        "match_method": "none",
        "matched_item": None,
        "candidates": candidates,
    }