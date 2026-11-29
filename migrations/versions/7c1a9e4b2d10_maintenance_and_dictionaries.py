"""maintenance and dictionaries

Revision ID: 7c1a9e4b2d10
Revises: 1fc7072ce7ce
Create Date: 2026-11-28

Таблицу works (прежний модуль) миграция НЕ удаляет: сначала согласовать с Ариной.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '7c1a9e4b2d10'
down_revision: Union[str, None] = '1fc7072ce7ce'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def pk():
    return sa.Column('id', sa.Integer(), primary_key=True)


def flag(name, default=False):
    # server_default нужен, чтобы вставки в обход ORM не падали
    return sa.Column(name, sa.Boolean(), nullable=False,
                     server_default=sa.true() if default else sa.false())


def ref(name, target, nullable=True):
    return sa.Column(name, sa.Integer(), sa.ForeignKey(target), nullable=nullable)


def created(name='created_at'):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now())


def text20(name, nullable=False):
    return sa.Column(name, sa.String(20), nullable=nullable)


def upgrade() -> None:
    # is_archived для branch_types/resource_types уже добавлен в cedba77897bd.
    op.create_table('equipment_types', pk(),
        sa.Column('name', sa.String(150), nullable=False, unique=True),
        sa.Column('description', sa.Text()),
        flag('is_archived'))
    op.create_table('work_types', pk(),
        sa.Column('name', sa.String(150), nullable=False, unique=True),
        sa.Column('code', sa.String(80), nullable=False, unique=True),
        sa.Column('description', sa.Text()),
        text20('default_periodicity'),
        flag('is_archived'))
    op.create_table('contractors', pk(),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('contact_person', sa.String(150)),
        sa.Column('phone', sa.String(50)),
        sa.Column('email', sa.String(150)),
        flag('is_archived'))
    op.create_table('equipment', pk(),
        ref('branch_id', 'branches.id', False),
        ref('equipment_type_id', 'equipment_types.id', False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('inventory_number', sa.String(100), unique=True),
        sa.Column('install_date', sa.Date()),
        text20('status'),
        sa.Column('responsible_person', sa.String(150)),
        sa.Column('next_maintenance_date', sa.Date()),
        flag('is_archived'),
        created())
    op.create_index('ix_equipment_branch_id', 'equipment', ['branch_id'])
    op.create_table('maintenance_tasks', pk(),
        ref('branch_id', 'branches.id', False),
        ref('work_type_id', 'work_types.id', False),
        ref('equipment_id', 'equipment.id'),
        ref('meter_id', 'meters.id'),
        sa.Column('title', sa.String(250), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('planned_date', sa.Date(), nullable=False),
        text20('status'),
        text20('periodicity'),
        ref('parent_task_id', 'maintenance_tasks.id'),
        ref('responsible_user_id', 'users.id'),
        ref('contractor_id', 'contractors.id'),
        sa.Column('planned_cost', sa.Numeric(12, 2)),
        sa.Column('actual_cost', sa.Numeric(12, 2)),
        sa.Column('completed_date', sa.Date()),
        ref('completed_by_id', 'users.id'),
        sa.Column('comment', sa.Text()),
        created(),
        sa.UniqueConstraint('parent_task_id', 'planned_date', name='uq_task_repeat'))
    for column in ('branch_id', 'equipment_id', 'planned_date', 'status'):
        op.create_index(f'ix_maintenance_tasks_{column}', 'maintenance_tasks', [column])
    op.create_table('maintenance_history', pk(),
        ref('task_id', 'maintenance_tasks.id', False),
        text20('old_status', True),
        text20('new_status'),
        ref('changed_by_id', 'users.id'),
        sa.Column('comment', sa.Text()),
        created('changed_at'))
    op.create_index('ix_maintenance_history_task_id', 'maintenance_history', ['task_id'])
    op.create_table('custom_fields', pk(),
        sa.Column('name', sa.String(150), nullable=False),
        sa.Column('key', sa.String(63), nullable=False, unique=True),
        text20('field_type'),
        ref('branch_type_id', 'branch_types.id'),
        flag('is_required'),
        flag('is_active', True),
        flag('is_archived'),
        created())
    op.create_table('custom_values', pk(),
        ref('field_id', 'custom_fields.id', False),
        ref('branch_id', 'branches.id', False),
        sa.Column('value', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
        ref('updated_by_id', 'users.id'),
        created('updated_at'),
        sa.UniqueConstraint('field_id', 'branch_id', name='uq_custom_value'))
    op.create_index('ix_custom_values_branch_id', 'custom_values', ['branch_id'])


def downgrade() -> None:
    for table in ('custom_values', 'custom_fields', 'maintenance_history', 'maintenance_tasks',
                  'equipment', 'contractors', 'work_types', 'equipment_types'):
        op.drop_table(table)

