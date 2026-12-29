"""Allow customer accounts to use email or phone independently.

Revision ID: d3a9c1e7b642
Revises: 9894c0fef46f
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa


revision = "d3a9c1e7b642"
down_revision = "9894c0fef46f"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "users",
        "email",
        existing_type=sa.String(length=150),
        nullable=True,
    )

    op.alter_column(
        "users",
        "phone",
        existing_type=sa.String(length=20),
        nullable=True,
    )

    op.create_check_constraint(
        "ck_users_at_least_one_contact",
        "users",
        "email IS NOT NULL OR phone IS NOT NULL",
    )


def downgrade():
    op.drop_constraint(
        "ck_users_at_least_one_contact",
        "users",
        type_="check",
    )

    op.alter_column(
        "users",
        "email",
        existing_type=sa.String(length=150),
        nullable=False,
    )

    op.alter_column(
        "users",
        "phone",
        existing_type=sa.String(length=20),
        nullable=False,
    )
