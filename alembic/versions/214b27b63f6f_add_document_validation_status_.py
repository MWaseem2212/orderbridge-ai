"""add document validation status constraint

Revision ID: 214b27b63f6f
Revises: fb9b71d3fcf1
Create Date: 2026-12-22 08:49:53.703082

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '214b27b63f6f'
down_revision: Union[str, Sequence[str], None] = 'fb9b71d3fcf1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        "ck_order_documents_validation_status",
        "order_documents",
        "validation_status IN "
        "('not_started', 'passed', 'review_required', 'failed')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_order_documents_validation_status",
        "order_documents",
        type_="check",
    )
