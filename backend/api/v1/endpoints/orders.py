from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.core.config import settings
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)
from backend.schemas.orders import (
    ERPNextCustomerCreateRequest,
    OrderCreate,
    OrderDeliveryDateUpdate,
    OrderResponse,
    OrderStatusUpdate,
)

router = APIRouter()


@router.post(
    "/",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = Order(
        customer_name=order_data.customer_name,
        customer_po_number=order_data.customer_po_number,
        po_date=order_data.po_date,
        delivery_date=order_data.delivery_date,
        currency=order_data.currency,
        total_amount=order_data.total_amount,
        status="draft",
        created_by_id=current_user.id,
    )

    db.add(order)

    try:
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise

    return order


@router.get(
    "/",
    response_model=list[OrderResponse],
)
def list_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Order)
        .where(Order.created_by_id == current_user.id)
        .order_by(Order.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def get_user_order(
    order_id: int,
    db: Session,
    user_id: int,
) -> Order:
    statement = select(Order).where(
        Order.id == order_id,
        Order.created_by_id == user_id,
    )

    order = db.scalar(statement)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return order


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
)
def get_order_detail(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_user_order(
        order_id=order_id,
        db=db,
        user_id=current_user.id,
    )



@router.patch(
    "/{order_id}/delivery-date",
    response_model=OrderResponse,
)
def update_order_delivery_date(
    order_id: int,
    date_data: OrderDeliveryDateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = get_user_order(
        order_id=order_id,
        db=db,
        user_id=current_user.id,
    )

    if order.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft orders can update the delivery date.",
        )

    if (
        order.erpnext_sales_order_id
        or order.sales_order_creation_status in {"creating", "unknown", "created"}
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Delivery date cannot change while Sales Order creation is in progress or complete.",
        )

    if order.po_date and date_data.delivery_date < order.po_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Delivery date cannot be earlier than the purchase order date.",
        )

    order.delivery_date = date_data.delivery_date
    db.commit()
    db.refresh(order)

    return order


@router.patch(
    "/{order_id}/status",
    response_model=OrderResponse,
)
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = get_user_order(
        order_id=order_id,
        db=db,
        user_id=current_user.id,
    )

    if order.status in {"cancelled", "rejected"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cancelled or rejected orders cannot be changed.",
        )

    if status_data.status == "cancelled":
        if order.erpnext_sales_order_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An order linked to an ERPNext Sales Order cannot be cancelled.",
            )

        if order.sales_order_creation_status in {
            "creating",
            "unknown",
            "created",
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Sales Order creation is in progress, completed, or has an unknown outcome.",
            )

    if status_data.status == "rejected":
        if order.erpnext_sales_order_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An order linked to an ERPNext Sales Order cannot be rejected.",
            )

        if order.sales_order_creation_status in {
            "creating",
            "unknown",
            "created",
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Sales Order creation is in progress, completed, or has an unknown outcome.",
            )
    order.status = status_data.status

    try:
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise

    return order


@router.post(
    "/{order_id}/erpnext-customer",
    status_code=status.HTTP_201_CREATED,
)
def create_erpnext_customer_for_order(
    order_id: int,
    customer_data: ERPNextCustomerCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = get_user_order(
        order_id=order_id,
        db=db,
        user_id=current_user.id,
    )

    if order.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft orders can be linked to a new customer.",
        )

    if order.erpnext_customer_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An ERPNext Customer is already linked to this order.",
        )

    latest_document = db.scalar(
        select(OrderDocument).where(OrderDocument.order_id == order.id)
        .order_by(OrderDocument.created_at.desc(), OrderDocument.id.desc())
    )
    matching = (latest_document.matching_results or {}) if latest_document else {}
    matched_customer = (matching.get("customer") or {}).get("matched_customer") or {}
    if matched_customer.get("name"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="An existing ERPNext Customer is already matched to this order.")

    customer_group = settings.erpnext_customer_group.strip()
    territory = settings.erpnext_territory.strip()

    if not customer_group or not territory:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Configure ERPNEXT_CUSTOMER_GROUP and ERPNEXT_TERRITORY "
                "in the backend environment before creating customers."
            ),
        )

    customer_payload = {
        "doctype": "Customer",
        "customer_name": customer_data.customer_name,
        "customer_type": "Company",
        "customer_group": customer_group,
        "territory": territory,
    }

    if customer_data.payment_terms:
        customer_payload["payment_terms"] = customer_data.payment_terms

    try:
        with ERPNextClient() as client:
            created_customer = client.create_document(
                "Customer",
                customer_payload,
            )

            customer_id = created_customer.get("name")

            if not isinstance(customer_id, str) or not customer_id.strip():
                raise ERPNextAPIError(
                    "ERPNext did not return the created Customer ID."
                )

            # Persist the Customer ID before creating the optional Address.
            order.erpnext_customer_id = customer_id
            order.customer_name = customer_data.customer_name

            try:
                db.commit()
                db.refresh(order)
            except Exception:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=(
                        "ERPNext Customer was created but its local link "
                        "could not be saved. Do not create it again manually."
                    ),
                )

            address_created = False

            if customer_data.address:
                address_payload = {
                    "doctype": "Address",
                    "address_title": customer_data.customer_name,
                    "address_type": "Billing",
                    "address_line1": customer_data.address,
                    "links": [
                        {
                            "link_doctype": "Customer",
                            "link_name": customer_id,
                        }
                    ],
                }

                if customer_data.phone:
                    address_payload["phone"] = customer_data.phone

                try:
                    client.create_document("Address", address_payload)
                    address_created = True
                except ERPNextAPIError:
                    # Customer remains linked locally. Do not create a
                    # second Customer because Address creation failed.
                    address_created = False

    except ERPNextConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    except ERPNextAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return {
        "order_id": order.id,
        "customer_name": order.customer_name,
        "erpnext_customer_id": order.erpnext_customer_id,
        "address_created": address_created,
    }
