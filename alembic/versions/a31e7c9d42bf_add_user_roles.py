"""Add roles to user accounts."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a31e7c9d42bf"
down_revision: Union[str, Sequence[str], None] = "9f4c2d8a7b61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            server_default="operator",
            nullable=False,
        ),
    )

    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('admin', 'manager', 'operator')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_column("users", "role")
