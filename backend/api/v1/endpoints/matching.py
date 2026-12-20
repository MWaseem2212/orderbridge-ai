from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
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
)
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)
from backend.services.erpnext_catalog import (
    get_customers,
    get_items,
    get_item_prices,
    get_stock_bins,
)
from backend.services.product_matching import (
    match_customer,
    match_product_line,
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

    extracted = PurchaseOrderExtraction.model_validate(
        document.extracted_data
    )

    try:
        with ERPNextClient() as client:

            customers = get_customers(client)
            items = get_items(client)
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

    customer_result = match_customer(
        extracted.customer_name,
        customers,
    )

    line_results = []

    for line in extracted.line_items:

        result = match_product_line(
            line.product_name,
            items,
        )

        selected_item = result["matched_item"]

        if selected_item is None and result["candidates"]:
            selected_item = result["candidates"][0]["item"]

        item_code = (
            selected_item.get("name")
            if selected_item
            else None
        )

        item_prices = [
            price for price in prices
            if price.get("item_code") == item_code
            and price.get("price_list") == settings.erpnext_price_list
            and price.get("selling")
        ]

        item_stock = [
            bin_record for bin_record in stock_bins
            if bin_record.get("item_code") == item_code
            and bin_record.get("warehouse") == settings.erpnext_warehouse
        ]

        line_results.append(
            {
                "source_product_name": line.product_name,
                "quantity": (
                    str(line.quantity)
                    if line.quantity is not None
                    else None
                ),
                "unit_price": (
                    str(line.unit_price)
                    if line.unit_price is not None
                    else None
                ),
                "line_total": (
                    str(line.line_total)
                    if line.line_total is not None
                    else None
                ),
                **result,
                "selling_prices": item_prices,
                "warehouse_stock": item_stock,
            }
        )

    requires_review = (
        customer_result["status"] != "matched"
        or any(
            result["status"] != "matched"
            for result in line_results
        )
    )

    document.matching_status = (
        "review_required" if requires_review else "completed"
    )

    document.matching_results = {
        "customer": customer_result,
        "line_items": line_results,
        "price_list": settings.erpnext_price_list,
        "warehouse": settings.erpnext_warehouse,
        "matched_at": datetime.now(UTC).isoformat(),
    }

    try:
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        raise

    return document