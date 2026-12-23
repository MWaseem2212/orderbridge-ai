from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from backend.models.order import Order
from backend.models.document import OrderDocument

from backend.api.dependencies import require_admin
from backend.core.database import get_db
from backend.core.security import hash_password
from backend.models.user import User
from backend.schemas.admin import AdminUserCreate, AdminUserUpdate
from backend.schemas.auth import UserResponse


router = APIRouter()


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return db.scalars(select(User).order_by(User.id)).all()


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    user_data: AdminUserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    email = str(user_data.email).lower()

    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=email,
        full_name=user_data.full_name.strip(),
        hashed_password=hash_password(user_data.password),
        role=user_data.role,
        is_active=True,
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    return user


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user_data: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    changes = user_data.model_dump(exclude_unset=True)

    if user.id == current_admin.id:
        if changes.get("is_active") is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account",
            )
        if changes.get("role") not in (None, "admin"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own administrator role",
            )

    if user.role == "admin" and (
        changes.get("role") not in (None, "admin")
        or changes.get("is_active") is False
    ):
        other_active_admin = db.scalar(
            select(User.id).where(
                User.role == "admin",
                User.is_active.is_(True),
                User.id != user.id,
            )
        )
        if other_active_admin is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The last active administrator cannot be demoted or deactivated",
            )

    for field, value in changes.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user

def _admin_order_status(order: Order, document: OrderDocument | None) -> str:
    if order.sales_order_creation_status == "created":
        return "approved"
    if order.status == "rejected":
        return "rejected"
    if order.status == "cancelled":
        return "cancelled"
    if order.sales_order_creation_status == "failed":
        return "failed"
    if document and (document.extraction_status == "failed" or document.validation_status == "failed"):
        return "failed"
    return "needs_review"


@router.get("/orders")
def admin_order_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    orders = db.scalars(
        select(Order).options(selectinload(Order.created_by), selectinload(Order.documents))
        .order_by(Order.created_at.desc())
    ).all()
    rows, operators = [], {}
    totals = {"total": len(orders), "pending": 0, "approved": 0, "rejected": 0, "failed": 0}
    for order in orders:
        docs = sorted(order.documents, key=lambda d: (d.created_at or order.created_at, d.id), reverse=True)
        doc = docs[0] if docs else None
        state = _admin_order_status(order, doc)
        if state == "needs_review":
            totals["pending"] += 1
        elif state in totals:
            totals[state] += 1
        user = order.created_by
        user_data = None
        if user:
            user_data = {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role}
            if user.role != "admin":
                stat = operators.setdefault(user.id, {
                    "id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role,
                    "total": 0, "pending": 0, "approved": 0, "rejected": 0, "failed": 0, "last_activity": None,
                })
                stat["total"] += 1
                key = "pending" if state == "needs_review" else state
                if key in stat:
                    stat[key] += 1
                when = order.updated_at or order.created_at
                if when and (stat["last_activity"] is None or when.isoformat() > stat["last_activity"]):
                    stat["last_activity"] = when.isoformat()
        rows.append({
            "id": order.id, "customer_name": order.customer_name,
            "erpnext_customer_id": order.erpnext_customer_id,
            "customer_po_number": order.customer_po_number,
            "po_date": order.po_date.isoformat() if order.po_date else None,
            "delivery_date": order.delivery_date.isoformat() if order.delivery_date else None,
            "currency": order.currency,
            "total_amount": str(order.total_amount) if order.total_amount is not None else None,
            "status": order.status, "erpnext_sales_order_id": order.erpnext_sales_order_id,
            "sales_order_creation_status": order.sales_order_creation_status,
            "created_at": order.created_at.isoformat() if order.created_at else None,
            "updated_at": order.updated_at.isoformat() if order.updated_at else None,
            "created_by_id": order.created_by_id, "operator": user_data, "derived_status": state,
            "latest_document": ({
                "id": doc.id, "original_filename": doc.original_filename,
                "extraction_status": doc.extraction_status, "matching_status": doc.matching_status,
                "validation_status": doc.validation_status,
            } if doc else None),
        })
    return {"orders": rows, "operators": sorted(operators.values(), key=lambda x: x["full_name"].lower()), "totals": totals}
