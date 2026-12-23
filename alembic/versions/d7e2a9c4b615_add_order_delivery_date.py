"""Add delivery date to orders."""

from alembic import op
import sqlalchemy as sa


revision = "d7e2a9c4b615"
down_revision = "c8d4e6f1a209"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("delivery_date", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "delivery_date")
