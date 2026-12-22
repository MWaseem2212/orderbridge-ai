from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.order import Order
from backend.models.user import User
from backend.schemas.orders import (
    OrderCreate,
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
