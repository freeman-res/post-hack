# backend/migrations/env.py
import sys
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool, create_engine
from alembic import context


current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(current_dir)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database.base import Base
from app.core.config import settings
from app.users.models import User
from app.branches.models import Region, Branch, BranchType
from app.resources.models import ResourceType, Meter, MeterReading, Tariff, Attendance
from app.core.audit_models import AuditLog
from app.branches.photo_models import BranchPhoto
from app.dictionaries.models import EquipmentType, WorkType, CustomField, CustomValue
from app.maintenance.models import Contractor, Equipment, MaintenanceTask, MaintenanceHistory
config = context.config

# Берем URL из нашего .env файла
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    # The legacy works table predates the maintenance module. Keep existing
    # rows; an autogenerate/check must not propose dropping this table.
    return not (type_ == "table" and reflected and name == "works")

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=settings.DATABASE_URL.startswith("sqlite")
    )
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = settings.DATABASE_URL
    
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, 
            target_metadata=target_metadata,
            include_object=include_object,
            render_as_batch=settings.DATABASE_URL.startswith("sqlite")
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
