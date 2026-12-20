"""Alembic migration environment for OpsPilot."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import app.models  # noqa: F401 - ensures all ORM models register on Base.metadata
from app.core.config import settings
from app.core.database import Base

# Alembic Config object providing access to alembic.ini values.
config = context.config

# Configure Python logging from alembic.ini when present.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Allow overriding sqlalchemy.url via `-x url=...` or settings.DATABASE_URL.
x_args = context.get_x_argument(as_dictionary=True)
resolved_url = x_args.get("url") or config.get_main_option("sqlalchemy.url") or settings.DATABASE_URL
if resolved_url:
    # Escape '%' so URL-encoded password characters (e.g. %40) do not break configparser.
    config.set_main_option("sqlalchemy.url", resolved_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without opening a DB connection)."""
    url = config.get_main_option("sqlalchemy.url")
    dialect_name = x_args.get("dialect") or ("mysql" if not url else None)

    context.configure(
        url=url or None,
        dialect_name=dialect_name,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against a live database."""
    url = config.get_main_option("sqlalchemy.url")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Copy backend/.env.example to backend/.env "
            "and set your MySQL connection string before running Alembic migrations."
        )

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
