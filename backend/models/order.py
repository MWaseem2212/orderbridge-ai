from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base


class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'cancelled', 'rejected')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "total_amount IS NULL OR total_amount > 0",
            name="ck_orders_total_amount_positive",
        ),
        CheckConstraint(
            "sales_order_creation_status IN "
            "('pending', 'creating', 'created', 'failed', 'unknown')",
            name="ck_orders_sales_order_creation_status",
        ),
        Index("ix_orders_created_by_id", "created_by_id"),
        Index("ix_orders_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    customer_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    erpnext_customer_id: Mapped[str | None] = mapped_column(
        String(140),
        nullable=True,
    )

    customer_po_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    po_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    delivery_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="PKR",
    )

    total_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft",
        server_default="draft",
    )

    # ERPNext Sales Order integration state.
    erpnext_sales_order_id: Mapped[str | None] = mapped_column(
        String(140),
        unique=True,
        nullable=True,
    )

    sales_order_creation_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    sales_order_approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    sales_order_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sales_order_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sales_order_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    created_by = relationship(
        "User",
        back_populates="orders",
        foreign_keys=[created_by_id],
    )

    sales_order_approved_by = relationship(
        "User",
        foreign_keys=[sales_order_approved_by_id],
    )

    documents = relationship(
        "OrderDocument",
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
