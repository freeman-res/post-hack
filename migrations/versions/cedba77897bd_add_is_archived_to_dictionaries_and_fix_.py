"""add is_archived to dictionaries and fix float readings

Revision ID: cedba77897bd
Revises: 44fd30ff1b3a
Create Date: 2026-11-29 08:48:29.087161

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'cedba77897bd'
down_revision: Union[str, None] = '44fd30ff1b3a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Добавляем is_archived в справочники
    op.add_column('branch_types', sa.Column('is_archived', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('resource_types', sa.Column('is_archived', sa.Boolean(), server_default='false', nullable=False))
    
    # Меняем тип показаний на Float
    op.alter_column('meters', 'initial_reading', type_=sa.Float(), existing_type=sa.Integer())
    op.alter_column('meter_readings', 'value', type_=sa.Float(), existing_type=sa.Integer())
    
    # Делаем visitors_count nullable
    op.alter_column('attendance', 'visitors_count', nullable=True)


def downgrade():
    op.alter_column('attendance', 'visitors_count', nullable=False)
    op.alter_column('meter_readings', 'value', type_=sa.Integer(), existing_type=sa.Float())
    op.alter_column('meters', 'initial_reading', type_=sa.Integer(), existing_type=sa.Float())
    op.drop_column('resource_types', 'is_archived')
    op.drop_column('branch_types', 'is_archived')