"""Allow rejected order status."""

from alembic import op

revision = "d84f2a91c6b3"
down_revision = "a31e7c9d42bf"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_orders_status", "orders", type_="check")
    op.create_check_constraint(
        "ck_orders_status",
        "orders",
        "status IN ('draft', 'cancelled', 'rejected')",
    )


def downgrade() -> None:
    op.execute("UPDATE orders SET status = 'cancelled' WHERE status = 'rejected'")
    op.drop_constraint("ck_orders_status", "orders", type_="check")
    op.create_check_constraint(
        "ck_orders_status",
        "orders",
        "status IN ('draft', 'cancelled')",
    )
