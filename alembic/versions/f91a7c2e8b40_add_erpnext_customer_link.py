"""Add ERPNext Customer link to orders."""

from alembic import op
import sqlalchemy as sa

revision = "f91a7c2e8b40"
down_revision = "d84f2a91c6b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("erpnext_customer_id", sa.String(length=140), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "erpnext_customer_id")
