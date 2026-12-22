from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user
from backend.core.config import settings
from backend.core.database import get_db
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.schemas.documents import (
    DocumentResponse,
    PurchaseOrderExtraction,
    ReviewEditsRequest,
)
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)
from backend.services.erpnext_catalog import (
    get_item_prices,
    get_stock_bins,
)
from backend.services.product_matching_agent import (
    AgentMatchingError,
    invoke_product_matching_agent,
)


router = APIRouter()


@router.post(
    "/{order_id}/documents/{document_id}/match",
    response_model=DocumentResponse,
)
def match_order_document(
    order_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(OrderDocument)
        .join(Order)
        .where(
            OrderDocument.id == document_id,
            OrderDocument.order_id == order_id,
            Order.created_by_id == current_user.id,
        )
    )

    document = db.scalar(statement)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    if document.extraction_status != "extracted":
        raise HTTPException(
            status_code=409,
            detail="Document must be extracted before matching.",
        )

    try:
        extracted = PurchaseOrderExtraction.model_validate(
            document.extracted_data
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Stored purchase-order extraction data is invalid.",
        ) from exc

    try:
        matching_result = invoke_product_matching_agent(
            extracted.model_dump(mode="json")
        )

        if not isinstance(matching_result, dict):
            raise AgentMatchingError(
                "Matching agent returned an invalid result."
            )

        customer_result = matching_result.get("customer")
        agent_lines = matching_result.get("line_items")

        if not isinstance(customer_result, dict):
            raise AgentMatchingError(
                "Matching agent returned an invalid customer decision."
            )

        if (
            not isinstance(agent_lines, list)
            or len(agent_lines) != len(extracted.line_items)
        ):
            raise AgentMatchingError(
                "Matching agent returned an invalid number of product decisions."
            )

        for result in agent_lines:
            if (
                not isinstance(result, dict)
                or result.get("status")
                not in {"matched", "review_required", "unmatched"}
            ):
                raise AgentMatchingError(
                    "Matching agent returned an invalid product decision."
                )

        with ERPNextClient() as client:
            prices = get_item_prices(client)
            stock_bins = get_stock_bins(client)

    except ERPNextConfigurationError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except ERPNextAPIError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except AgentMatchingError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Purchase-order matching could not be completed.",
        ) from exc

    line_results = []

    for extracted_line, result in zip(
        extracted.line_items,
        agent_lines,
        strict=True,
    ):
        selected_item = result.get("matched_item")

        item_code = (
            selected_item.get("name")
            if isinstance(selected_item, dict)
            and result["status"] == "matched"
            else None
        )

        item_prices = [
            price
            for price in prices
            if price.get("item_code") == item_code
            and price.get("price_list") == settings.erpnext_price_list
            and price.get("selling")
        ]

        item_stock = [
            stock
            for stock in stock_bins
            if stock.get("item_code") == item_code
            and stock.get("warehouse") == settings.erpnext_warehouse
        ]

        line_results.append(
            {
                "source_product_name": extracted_line.product_name,
                "quantity": (
                    str(extracted_line.quantity)
                    if extracted_line.quantity is not None
                    else None
                ),
                "unit_price": (
                    str(extracted_line.unit_price)
                    if extracted_line.unit_price is not None
                    else None
                ),
                "line_total": (
                    str(extracted_line.line_total)
                    if extracted_line.line_total is not None
                    else None
                ),
                **result,
                "selling_prices": item_prices,
                "warehouse_stock": item_stock,
            }
        )

    requires_review = (
        customer_result.get("status") != "matched"
        or any(
            result["status"] != "matched"
            for result in line_results
        )
    )

    # Previous validation is no longer valid after matching changes.
    document.validation_status = "not_started"
    document.validation_results = None

    document.matching_status = (
        "review_required"
        if requires_review
        else "completed"
    )

    document.matching_results = {
        "customer": customer_result,
        "line_items": line_results,
        "price_list": settings.erpnext_price_list,
        "warehouse": settings.erpnext_warehouse,
        "matching_engine": "langgraph",
        "matched_at": datetime.now(UTC).isoformat(),
    }

    try:
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        raise

    return document

@router.patch(
    "/{order_id}/documents/{document_id}/review",
    response_model=DocumentResponse,
)
def save_order_document_review(
    order_id: int,
    document_id: int,
    review_data: ReviewEditsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(OrderDocument)
        .join(Order)
        .where(
            OrderDocument.id == document_id,
            OrderDocument.order_id == order_id,
            Order.created_by_id == current_user.id,
        )
    )
    document = db.scalar(statement)

    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    order = db.get(Order, order_id)
    if order is None or order.created_by_id != current_user.id:
        raise HTTPException(status_code=404, detail="Order not found.")

    if order.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft orders can be edited.",
        )

    if order.sales_order_creation_status in {"creating", "unknown", "created"}:
        raise HTTPException(
            status_code=409,
            detail="Review edits are blocked by the Sales Order integration state.",
        )

    if document.extraction_status != "extracted" or not document.matching_results:
        raise HTTPException(
            status_code=409,
            detail="Extract and match the document before editing its review.",
        )

    matching = dict(document.matching_results)
    lines = list(matching.get("line_items") or [])

    seen = set()
    for edit in review_data.line_items:
        if edit.line_index in seen:
            raise HTTPException(
                status_code=422,
                detail="A line item can only be edited once per request.",
            )
        seen.add(edit.line_index)

        if edit.line_index >= len(lines):
            raise HTTPException(
                status_code=422,
                detail="Review line index is out of range.",
            )

    try:
        with ERPNextClient() as client:
            prices = get_item_prices(client)
            stock_bins = get_stock_bins(client)
    except ERPNextConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ERPNextAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    for edit in review_data.line_items:
        line = dict(lines[edit.line_index])
        candidates = line.get("candidates") or []
        current = line.get("matched_item")

        allowed = {
            item.get("name"): item
            for item in candidates
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
        if isinstance(current, dict) and isinstance(current.get("name"), str):
            allowed[current["name"]] = current

        selected = allowed.get(edit.item_code)
        if selected is None:
            raise HTTPException(
                status_code=422,
                detail=f"Item {edit.item_code} is not an approved matching candidate for line {edit.line_index + 1}.",
            )

        selected_prices = [
            price for price in prices
            if price.get("item_code") == edit.item_code
            and price.get("price_list") == settings.erpnext_price_list
            and price.get("selling")
        ]
        selected_stock = [
            stock for stock in stock_bins
            if stock.get("item_code") == edit.item_code
            and stock.get("warehouse") == settings.erpnext_warehouse
        ]

        line["matched_item"] = selected
        line["status"] = "matched"
        line["quantity"] = str(edit.quantity)
        line["unit_price"] = str(edit.unit_price)
        line["line_total"] = str(edit.quantity * edit.unit_price)
        line["selling_prices"] = selected_prices
        line["warehouse_stock"] = selected_stock
        lines[edit.line_index] = line

    matching["line_items"] = lines
    matching["review_updated_at"] = datetime.now(UTC).isoformat()

    document.matching_results = matching
    document.matching_status = (
        "completed"
        if matching.get("customer", {}).get("status") == "matched"
        and all(line.get("status") == "matched" for line in lines)
        else "review_required"
    )

    # Keep edited quantities and rates in the extraction used by validation.
    extracted_data = dict(document.extracted_data or {})
    extracted_lines = list(extracted_data.get("line_items") or [])
    for edit in review_data.line_items:
        source = dict(extracted_lines[edit.line_index])
        source["quantity"] = str(edit.quantity)
        source["unit_price"] = str(edit.unit_price)
        source["line_total"] = str(edit.quantity * edit.unit_price)
        extracted_lines[edit.line_index] = source
    extracted_data["line_items"] = extracted_lines
    document.extracted_data = extracted_data

    # Any edit invalidates the previous validation decision.
    document.validation_status = "not_started"
    document.validation_results = None

    try:
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        raise

    return document
