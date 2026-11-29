"""add branch_photos table

Revision ID: 1fc7072ce7ce
Revises: 503ac3fec7cc
Create Date: 2026-11-29 09:07:32.141773

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '1fc7072ce7ce'
down_revision: Union[str, None] = '503ac3fec7cc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Создаём таблицу branch_photos
    op.create_table('branch_photos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('branch_id', sa.Integer(), nullable=False),
        sa.Column('photo_url', sa.String(), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(), nullable=True),
        sa.Column('uploaded_by', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_branch_photos_id'), 'branch_photos', ['id'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_branch_photos_id'), table_name='branch_photos')
    op.drop_table('branch_photos')
