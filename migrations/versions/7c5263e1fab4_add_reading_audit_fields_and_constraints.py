"""add reading audit fields, numeric(12,4) types and db constraints

Revision ID: 7c5263e1fab4
Revises: 1fc7072ce7ce
Create Date: 2026-11-29 12:45:00.000000

Этап 1 (ТЗ п. 2, 5, 6):
- meter_readings: + created_by (FK users.id), + source (default 'manual')
- показания/тарифы: Float -> Numeric(12, 4) (точные значения, без потерь float)
- ограничения целостности: уникальность показаний и посещаемости,
  неотрицательные значения, корректные периоды тарифов, положительная площадь
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '7c5263e1fab4'
down_revision: Union[str, None] = '1fc7072ce7ce'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- 0. users.role: PG-ENUM -> VARCHAR ---
    # В 19d889497199 колонка ошибочно создана как native enum (USERROLE), тогда как
    # модель и seed используют обычные lowercase-строки ("admin", "branch_head"...).
    # Без этого чистый прогон миграций ломает заведение демо-аккаунтов (ТЗ п. 10).
    op.alter_column(
        'users', 'role',
        type_=sa.String(length=50), existing_type=postgresql.ENUM(
            'EMPLOYEE', 'BRANCH_HEAD', 'MAINTENANCE', 'REGIONAL_MANAGER', 'ADMIN',
            name='userrole',
        ),
        existing_nullable=False,
        postgresql_using="lower(users.role::text)",
    )
    op.execute("DROP TYPE IF EXISTS userrole")

    # --- 1. Новые поля meter_readings (автор и источник показания, ТЗ п. 5) ---
    op.add_column('meter_readings', sa.Column('created_by', sa.Integer(), nullable=True))
    op.add_column(
        'meter_readings',
        sa.Column('source', sa.String(), server_default='manual', nullable=False),
    )
    op.create_foreign_key(
        'fk_meter_readings_created_by',
        'meter_readings', 'users',
        ['created_by'], ['id'],
    )
    op.create_index(op.f('ix_meter_readings_created_by'), 'meter_readings', ['created_by'], unique=False)

    # --- 2. Точные числовые типы: Float -> Numeric(12, 4) ---
    op.alter_column(
        'meter_readings', 'value',
        type_=sa.Numeric(12, 4), existing_type=sa.Float(), existing_nullable=False,
    )
    op.alter_column(
        'meters', 'initial_reading',
        type_=sa.Numeric(12, 4), existing_type=sa.Float(), existing_nullable=False,
    )
    op.alter_column(
        'tariffs', 'price',
        type_=sa.Numeric(12, 4), existing_type=sa.Float(), existing_nullable=False,
    )

    # --- 3. Защитная дедупликация перед уникальными ограничениями ---
    # (приложение дубликаты не создаёт, но гонки при импорте теоретически возможны;
    #  сохраняем самую раннюю запись по id)
    op.execute(
        """
        DELETE FROM meter_readings
        WHERE id NOT IN (
            SELECT MIN(id) FROM meter_readings GROUP BY meter_id, reading_date
        )
        """
    )
    op.execute(
        """
        DELETE FROM attendance
        WHERE id NOT IN (
            SELECT MIN(id) FROM attendance GROUP BY branch_id, year, month
        )
        """
    )

    # --- 4. Ограничения целостности ---
    # Показания: одно на счётчик за дату снятия, значение >= 0
    op.create_unique_constraint(
        'uq_meter_reading_date', 'meter_readings', ['meter_id', 'reading_date'],
    )
    op.create_check_constraint(
        'ck_reading_value_non_negative', 'meter_readings', 'value >= 0',
    )
    # Посещаемость: одна запись на отделение за месяц, значение >= 0
    op.create_unique_constraint(
        'uq_attendance_branch_period', 'attendance', ['branch_id', 'year', 'month'],
    )
    op.create_check_constraint(
        'ck_attendance_non_negative', 'attendance', 'visitors_count >= 0',
    )
    # Отделения: площадь, если задана, положительна
    op.create_check_constraint(
        'ck_branch_area_positive', 'branches', 'area > 0',
    )
    # Тарифы: конец периода действия не раньше начала (NULL = бессрочно)
    op.create_check_constraint(
        'ck_tariff_dates_valid', 'tariffs',
        'valid_to IS NULL OR valid_to >= valid_from',
    )


def downgrade() -> None:
    # --- 0. Возвращаем users.role в PG-ENUM ---
    userrole = postgresql.ENUM(
        'EMPLOYEE', 'BRANCH_HEAD', 'MAINTENANCE', 'REGIONAL_MANAGER', 'ADMIN',
        name='userrole', create_type=False,
    )
    userrole.create(op.get_bind(), checkfirst=True)
    op.alter_column(
        'users', 'role',
        type_=userrole, existing_type=sa.String(length=50), existing_nullable=False,
        postgresql_using="upper(users.role)",
    )

    # --- 4. Снимаем ограничения ---
    op.drop_constraint('ck_tariff_dates_valid', 'tariffs', type_='check')
    op.drop_constraint('ck_branch_area_positive', 'branches', type_='check')
    op.drop_constraint('ck_attendance_non_negative', 'attendance', type_='check')
    op.drop_constraint('uq_attendance_branch_period', 'attendance', type_='unique')
    op.drop_constraint('ck_reading_value_non_negative', 'meter_readings', type_='check')
    op.drop_constraint('uq_meter_reading_date', 'meter_readings', type_='unique')

    # --- 2. Возвращаем Float ---
    op.alter_column(
        'tariffs', 'price',
        type_=sa.Float(), existing_type=sa.Numeric(12, 4), existing_nullable=False,
    )
    op.alter_column(
        'meters', 'initial_reading',
        type_=sa.Float(), existing_type=sa.Numeric(12, 4), existing_nullable=False,
    )
    op.alter_column(
        'meter_readings', 'value',
        type_=sa.Float(), existing_type=sa.Numeric(12, 4), existing_nullable=False,
    )

    # --- 1. Убираем новые поля ---
    op.drop_index(op.f('ix_meter_readings_created_by'), table_name='meter_readings')
    op.drop_constraint('fk_meter_readings_created_by', 'meter_readings', type_='foreignkey')
    op.drop_column('meter_readings', 'source')
    op.drop_column('meter_readings', 'created_by')
