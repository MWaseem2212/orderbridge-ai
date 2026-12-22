
"""add ERPNext Sales Order integration fields

Revision ID: 9f4c2d8a7b61
Revises: 214b27b63f6f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9f4c2d8a7b61"
down_revision: Union[str, Sequence[str], None] = "214b27b63f6f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "erpnext_sales_order_id",
            sa.String(length=140),
            nullable=True,
        ),
    )

    op.create_unique_constraint(
        "uq_orders_erpnext_sales_order_id",
        "orders",
        ["erpnext_sales_order_id"],
    )

    op.add_column(
        "orders",
        sa.Column(
            "sales_order_creation_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
    )

    op.add_column(
        "orders",
        sa.Column(
            "sales_order_approved_by_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "orders",
        sa.Column(
            "sales_order_approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "orders",
        sa.Column(
            "sales_order_created_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "orders",
        sa.Column(
            "sales_order_error",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_orders_sales_order_approved_by_users",
        "orders",
        "users",
        ["sales_order_approved_by_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_orders_sales_order_creation_status",
        "orders",
        "sales_order_creation_status IN "
        "('pending', 'creating', 'created', 'failed', 'unknown')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_orders_sales_order_creation_status",
        "orders",
        type_="check",
    )

    op.drop_constraint(
        "fk_orders_sales_order_approved_by_users",
        "orders",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_orders_erpnext_sales_order_id",
        "orders",
        type_="unique",
    )

    op.drop_column("orders", "sales_order_error")
    op.drop_column("orders", "sales_order_created_at")
    op.drop_column("orders", "sales_order_approved_at")
    op.drop_column("orders", "sales_order_approved_by_id")
    op.drop_column("orders", "sales_order_creation_status")
    op.drop_column("orders", "erpnext_sales_order_id")
