import hashlib
import logging
from pathlib import Path
from uuid import uuid4

from fastapi.responses import FileResponse
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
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
from backend.services.pdf_extraction import extract_pdf_text
from backend.services.purchase_order_extraction import (
    extract_purchase_order,
)


router = APIRouter()

logger = logging.getLogger(__name__)


def get_owned_order(
    order_id: int,
    user_id: int,
    db: Session,
) -> Order:

    order = db.scalar(
        select(Order).where(
            Order.id == order_id,
            Order.created_by_id == user_id,
        )
    )

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return order


def get_owned_document(
    document_id: int,
    order_id: int,
    user_id: int,
    db: Session,
) -> OrderDocument:

    document = db.scalar(
        select(OrderDocument)
        .join(Order)
        .where(
            OrderDocument.id == document_id,
            OrderDocument.order_id == order_id,
            Order.created_by_id == user_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    return document


def apply_extracted_order_data(
    order: Order,
    extracted: PurchaseOrderExtraction,
) -> None:

    # Correct earlier extraction errors while no ERPNext customer is linked.
    if extracted.customer_name and not order.erpnext_customer_id:
        order.customer_name = extracted.customer_name.strip()

    if not order.customer_po_number and extracted.customer_po_number:
        order.customer_po_number = extracted.customer_po_number.strip()

    if order.po_date is None and extracted.po_date:
        order.po_date = extracted.po_date

    if order.delivery_date is None and extracted.delivery_date is not None:
        order.delivery_date = extracted.delivery_date

    if extracted.currency:
        order.currency = extracted.currency.strip().upper()

    if order.total_amount is None and extracted.total_amount is not None:
        order.total_amount = extracted.total_amount


def get_document_path(document: OrderDocument) -> Path:

    return settings.pdf_storage_dir / document.storage_key


def mark_document_failed(
    document: OrderDocument,
    db: Session,
) -> None:

    document.extraction_status = "failed"
    document.extraction_error = (
        "Document processing failed. Please retry extraction."
    )

    db.commit()
    db.refresh(document)


@router.post(
    "/{order_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_order_document(
    order_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    order = get_owned_order(
        order_id,
        current_user.id,
        db,
    )

    filename = Path(
        (file.filename or "").replace("\\", "/")
    ).name

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=415,
            detail="Only PDF files are supported.",
        )

    file_content = await file.read(
        settings.max_pdf_size_bytes + 1
    )

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    if len(file_content) > settings.max_pdf_size_bytes:
        raise HTTPException(
            status_code=413,
            detail="PDF exceeds the maximum allowed file size.",
        )

    storage_key = f"{uuid4().hex}.pdf"

    settings.pdf_storage_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = settings.pdf_storage_dir / storage_key

    file_path.write_bytes(file_content)

    document = OrderDocument(
        order_id=order.id,
        uploaded_by_id=current_user.id,
        original_filename=filename,
        storage_key=storage_key,
        sha256=hashlib.sha256(file_content).hexdigest(),
        file_size_bytes=len(file_content),
        extraction_status="uploaded",
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise

    # PDF parsing is isolated from database operations.
    try:
        extracted_text = extract_pdf_text(file_path)

    except Exception:
        logger.exception(
            "PDF parsing failed for document %s",
            document.id,
        )

        mark_document_failed(document, db)
        return document

    document.extracted_text = extracted_text
    db.commit()

    # LLM extraction is handled separately.
    try:
        extracted_data = extract_purchase_order(
            extracted_text
        )

    except Exception:
        logger.exception(
            "Purchase Order extraction failed for document %s",
            document.id,
        )

        mark_document_failed(document, db)
        return document

    document.extracted_data = extracted_data.model_dump(
        mode="json"
    )

    document.extraction_status = "extracted"
    document.extraction_error = None

    apply_extracted_order_data(
        order,
        extracted_data,
    )

    db.commit()
    db.refresh(document)

    return document


@router.get(
    "/{order_id}/documents/{document_id}/file",
)
def view_order_document_pdf(
    order_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = get_owned_document(
        document_id,
        order_id,
        current_user.id,
        db,
    )

    storage_root = settings.pdf_storage_dir.resolve()
    file_path = get_document_path(document).resolve()

    if file_path.parent != storage_root or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file not found.",
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=document.original_filename,
        content_disposition_type="inline",
    )

@router.get(
    "/{order_id}/documents",
    response_model=list[DocumentResponse],
)
def list_order_documents(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    get_owned_order(
        order_id,
        current_user.id,
        db,
    )

    return db.scalars(
        select(OrderDocument)
        .where(OrderDocument.order_id == order_id)
        .order_by(OrderDocument.created_at.desc())
    ).all()


@router.post(
    "/{order_id}/documents/{document_id}/extract",
    response_model=DocumentResponse,
)
def retry_document_extraction(
    order_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    document = get_owned_document(
        document_id,
        order_id,
        current_user.id,
        db,
    )

    order = get_owned_order(
        order_id,
        current_user.id,
        db,
    )

    if document.extraction_status == "extracted":
        downstream_started = (
            document.matching_status != "not_started"
            or document.validation_status != "not_started"
            or order.status != "draft"
            or bool(order.erpnext_customer_id)
            or bool(order.erpnext_sales_order_id)
            or order.sales_order_creation_status in ("creating", "unknown", "created")
        )
        if downstream_started:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Re-extraction is blocked after matching, validation, "
                    "ERPNext customer linking, or Sales Order processing."
                ),
            )

    if not document.extracted_text:
        try:
            document.extracted_text = extract_pdf_text(
                get_document_path(document)
            )

            db.commit()

        except Exception:
            logger.exception(
                "PDF parsing retry failed for document %s",
                document.id,
            )

            mark_document_failed(document, db)

            raise HTTPException(
                status_code=422,
                detail="PDF could not be parsed.",
            )

    try:
        extracted_data = extract_purchase_order(
            document.extracted_text
        )

    except Exception:
        logger.exception(
            "LLM extraction retry failed for document %s",
            document.id,
        )

        mark_document_failed(document, db)

        raise HTTPException(
            status_code=502,
            detail="Purchase Order extraction failed.",
        )

    document.extracted_data = extracted_data.model_dump(
        mode="json"
    )

    document.extraction_status = "extracted"
    document.extraction_error = None

    apply_extracted_order_data(
        order,
        extracted_data,
    )

    db.commit()
    db.refresh(document)

    return document