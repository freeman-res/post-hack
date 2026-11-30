"""Align required branch/user flags with their ORM definitions.

Revision ID: e5b8a2d7c901
Revises: d491f0a82c61
"""

from alembic import op
import sqlalchemy as sa


revision = "e5b8a2d7c901"
down_revision = "d491f0a82c61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing rows may contain NULL because the original schema allowed it.
    op.execute("UPDATE branches SET is_archived = FALSE WHERE is_archived IS NULL")
    op.execute("UPDATE users SET is_active = TRUE WHERE is_active IS NULL")
    op.alter_column("branches", "is_archived", existing_type=sa.Boolean(),
                    existing_server_default=sa.false(), nullable=False)
    op.alter_column("users", "is_active", existing_type=sa.Boolean(),
                    nullable=False)


def downgrade() -> None:
    op.alter_column("users", "is_active", existing_type=sa.Boolean(),
                    nullable=True)
    op.alter_column("branches", "is_archived", existing_type=sa.Boolean(),
                    existing_server_default=sa.false(), nullable=True)
