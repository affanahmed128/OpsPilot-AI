"""Tests for root, application health, and database health endpoints."""

from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import DatabaseNotConfiguredError, get_db
from app.main import app


def test_root_endpoint(client: TestClient) -> None:
    """GET / returns API metadata and Swagger docs link."""
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["application"] == "OpsPilot"
    assert body["status"] == "running"
    assert body["docs"] == "/docs"


def test_health_endpoint(client: TestClient) -> None:
    """GET /health returns expected liveness payload."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "OpsPilot",
    }


def test_database_health_connected(client: TestClient) -> None:
    """GET /health/db returns 200 when the database responds to SELECT 1."""
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }


def test_database_health_unconfigured() -> None:
    """GET /health/db returns 503 when DATABASE_URL is not configured."""

    def _raise_unconfigured() -> Generator[None, None, None]:
        raise DatabaseNotConfiguredError("DATABASE_URL missing")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = _raise_unconfigured
    try:
        with TestClient(app) as local_client:
            response = local_client.get("/health/db")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is not configured."}


def test_database_health_unavailable() -> None:
    """GET /health/db returns 503 when executing SELECT 1 raises a DB error."""

    class _BrokenSession:
        def execute(self, *_: object, **__: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def _override_broken() -> Generator[_BrokenSession, None, None]:
        yield _BrokenSession()

    app.dependency_overrides[get_db] = _override_broken
    try:
        with TestClient(app) as local_client:
            response = local_client.get("/health/db")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is unavailable."}
