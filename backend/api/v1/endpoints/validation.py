from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.schemas.documents import (
    DocumentResponse,
    PurchaseOrderExtraction,
)
from backend.services.order_validation import validate_purchase_order


router = APIRouter()


@router.post(
    "/{order_id}/documents/{document_id}/validate",
    response_model=DocumentResponse,
)
def validate_order_document(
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
            detail="Document must be extracted before validation.",
        )

    if document.matching_status == "not_started":
        raise HTTPException(
            status_code=409,
            detail="Document must be matched before validation.",
        )

    if not document.matching_results:
        raise HTTPException(
            status_code=409,
            detail="Matching results are unavailable.",
        )

    extracted = PurchaseOrderExtraction.model_validate(
        document.extracted_data
    )

    duplicate_po = False

    if extracted.customer_po_number:
        duplicate_statement = select(Order.id).where(
            Order.customer_po_number
            == extracted.customer_po_number,
            Order.id != order_id,
        ).limit(1)

        duplicate_po = (
            db.scalar(duplicate_statement) is not None
        )

    validation_results = validate_purchase_order(
        extracted=extracted,
        matching_results=document.matching_results,
        duplicate_po=duplicate_po,
    )

    document.validation_status = validation_results["status"]
    document.validation_results = validation_results

    try:
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        raise

    return document
