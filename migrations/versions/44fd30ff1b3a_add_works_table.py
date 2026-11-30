"""add works table

Revision ID: 44fd30ff1b3a
Revises: 19d889497199
Create Date: 2026-11-28 13:49:57.602923
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '44fd30ff1b3a'
down_revision: Union[str, None] = '19d889497199'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table('works',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('branch_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='planned'),
        sa.Column('planned_date', sa.DateTime(), nullable=False),
        sa.Column('completed_date', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_works_id'), 'works', ['id'], unique=False)
    op.create_index(op.f('ix_works_branch_id'), 'works', ['branch_id'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_works_branch_id'), table_name='works')
    op.drop_index(op.f('ix_works_id'), table_name='works')
    op.drop_table('works')