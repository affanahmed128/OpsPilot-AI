"""Shared Pytest fixtures using an isolated test database.

By default, tests run against an in-memory SQLite database with foreign keys
enabled so destructive tests can never touch the development MySQL database.
Set ``TEST_DATABASE_URL`` to run the suite against a dedicated test MySQL DB.
"""

import os
from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - register all ORM models on Base.metadata
from app.core.database import Base, get_db
from app.main import app


def _create_test_engine() -> Engine:
    """Create an isolated SQLAlchemy engine for tests."""
    test_db_url = os.getenv("TEST_DATABASE_URL", "sqlite://")

    if test_db_url.startswith("sqlite"):
        engine = create_engine(
            test_db_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection: Any, _: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(test_db_url, pool_pre_ping=True)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Yield a fresh database session with clean tables for each test."""
    engine = _create_test_engine()
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Yield a FastAPI TestClient wired to the isolated test DB session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def sample_application(client: TestClient) -> dict[str, Any]:
    """Create and return a reusable monitored application via the API."""
    response = client.post(
        "/api/v1/applications",
        json={
            "name": "payments-api",
            "description": "Processes checkout and billing requests.",
            "environment": "production",
            "base_url": "https://payments.example.com",
        },
    )
    assert response.status_code == 201
    return response.json()
