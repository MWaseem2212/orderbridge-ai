import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.schemas.orders import (
    SalesOrderApprovalRequest,
    SalesOrderIntegrationResponse,
)
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)
from backend.services.sales_order import (
    SalesOrderPreparationError,
    build_sales_order_payload,
)


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/{order_id}/documents/{document_id}/sales-order",
    response_model=SalesOrderIntegrationResponse,
)
def approve_and_create_sales_order(
    order_id: int,
    document_id: int,
    approval: SalesOrderApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Order, OrderDocument)
        .join(
            OrderDocument,
            OrderDocument.order_id == Order.id,
        )
        .where(
            Order.id == order_id,
            OrderDocument.id == document_id,
            Order.created_by_id == current_user.id,
        )
    )

    result = db.execute(statement).first()

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order or document not found.",
        )

    order, document = result

    if order.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cancelled orders cannot create Sales Orders.",
        )

    if order.erpnext_sales_order_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An ERPNext Sales Order already exists for this order.",
        )

    if order.sales_order_creation_status in {"creating", "unknown"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Sales Order creation is already in progress or its "
                "outcome is unknown. Automatic retry is blocked."
            ),
        )

    if document.validation_status != "passed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase order validation must pass before approval.",
        )

    try:
        payload = build_sales_order_payload(order, document)
    except SalesOrderPreparationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    # Atomic state transition prevents two requests from starting
    # creation for the same local order.
    claim = db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.created_by_id == current_user.id,
            Order.erpnext_sales_order_id.is_(None),
            Order.sales_order_creation_status.in_(
                ["pending", "failed"]
            ),
            Order.status == "draft",
        )
        .values(
            sales_order_creation_status="creating",
            sales_order_approved_by_id=current_user.id,
            sales_order_approved_at=datetime.now(UTC),
            sales_order_error=None,
        )
    )

    if claim.rowcount != 1:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sales Order creation cannot be started for this order.",
        )

    try:
        # Persist the claim before contacting ERPNext.
        db.commit()
    except Exception:
        db.rollback()
        raise

    try:
        with ERPNextClient() as client:
            created_document = client.create_document(
                "Sales Order",
                payload,
            )

        sales_order_id = created_document.get("name")

        if (
            not isinstance(sales_order_id, str)
            or not sales_order_id.strip()
        ):
            raise ERPNextAPIError(
                "ERPNext creation response did not contain a Sales Order ID."
            )

    except ERPNextConfigurationError as exc:
        order.sales_order_creation_status = "failed"
        order.sales_order_error = str(exc)

        db.commit()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    except ERPNextAPIError as exc:
        # HTTP rejection means ERPNext returned a definite failure.
        # Network/response uncertainty must not be retried automatically.
        if (
            exc.status_code is None
            or exc.status_code == 408
            or exc.status_code >= 500
        ):
            order.sales_order_creation_status = "unknown"
        else:
            order.sales_order_creation_status = "failed"

        order.sales_order_error = str(exc)

        try:
            db.commit()
        except Exception:
            db.rollback()
            logger.exception(
                "Could not persist ERPNext Sales Order failure state."
            )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "ERPNext Sales Order creation failed."
                if exc.status_code is not None
                else (
                    "ERPNext creation outcome is unknown. "
                    "Automatic retry is blocked."
                )
            ),
        ) from exc

    except Exception as exc:
        order.sales_order_creation_status = "unknown"
        order.sales_order_error = (
            "Unexpected error while confirming ERPNext creation."
        )

        try:
            db.commit()
        except Exception:
            db.rollback()
            logger.exception(
                "Could not persist uncertain Sales Order state."
            )

        logger.exception(
            "Unexpected ERPNext Sales Order integration error."
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Sales Order creation outcome is unknown. "
                "Automatic retry is blocked."
            ),
        ) from exc

    order.erpnext_sales_order_id = sales_order_id
    order.sales_order_creation_status = "created"
    order.sales_order_created_at = datetime.now(UTC)
    order.sales_order_error = None

    try:
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()

        logger.exception(
            "ERPNext Sales Order %s was created but its local "
            "reference could not be saved.",
            sales_order_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "ERPNext Sales Order was created, but local persistence "
                "failed. Do not retry automatically."
            ),
        )

    return {
        "order_id": order.id,
        "erpnext_sales_order_id": order.erpnext_sales_order_id,
        "sales_order_creation_status": order.sales_order_creation_status,
        "sales_order_approved_at": order.sales_order_approved_at,
        "sales_order_created_at": order.sales_order_created_at,
        "sales_order_error": order.sales_order_error,
    }
