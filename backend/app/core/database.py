"""Database engine, session factory, and declarative base for MySQL (SQLAlchemy 2.0)."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# Consistent naming convention so Alembic generates predictable constraint/index names in MySQL.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.0 ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy engine for the given database URL."""
    engine_kwargs: dict[str, Any] = {
        # Verify connections before reuse to prevent "MySQL server has gone away" errors.
        "pool_pre_ping": True,
        "echo": settings.DEBUG,
    }

    if database_url.startswith("sqlite"):
        # SQLite is only used if someone runs isolated local tests without MySQL.
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        # Connection pool tuning for MySQL.
        engine_kwargs["pool_recycle"] = 1800
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    return create_engine(database_url, **engine_kwargs)


engine: Engine | None = build_engine(settings.DATABASE_URL) if settings.DATABASE_URL else None
SessionLocal: sessionmaker[Session] | None = (
    sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    if engine is not None
    else None
)


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when a database session is requested without DATABASE_URL configured."""


def get_session_factory() -> sessionmaker[Session]:
    """Return the active session factory, raising a clear error if DB is unconfigured."""
    if SessionLocal is None:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured. Copy backend/.env.example to backend/.env "
            "and set your MySQL connection string."
        )
    return SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides one scoped SQLAlchemy session per request."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
