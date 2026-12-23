"""Allow order creation before PDF customer extraction."""

import sqlalchemy as sa
from alembic import op

revision = "c8d4e6f1a209"
down_revision = "f91a7c2e8b40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "orders",
        "customer_name",
        existing_type=sa.String(length=150),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "orders",
        "customer_name",
        existing_type=sa.String(length=150),
        nullable=False,
    )
