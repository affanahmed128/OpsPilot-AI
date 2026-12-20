"""Tests for Application CRUD API endpoints."""

import uuid
from typing import Any

from fastapi.testclient import TestClient


def test_create_application(client: TestClient) -> None:
    """POST /api/v1/applications creates and returns a new application."""
    response = client.post(
        "/api/v1/applications",
        json={
            "name": "  auth-service  ",
            "description": "Handles login and tokens.",
            "environment": "staging",
            "base_url": "https://auth.staging.example.com",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert uuid.UUID(data["id"])
    assert data["name"] == "auth-service"
    assert data["environment"] == "staging"
    assert data["is_active"] is True
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_create_duplicate_application_returns_409(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Duplicate (name, environment) is rejected with 409 Conflict."""
    response = client.post(
        "/api/v1/applications",
        json={
            "name": sample_application["name"],
            "environment": sample_application["environment"],
        },
    )
    assert response.status_code == 409


def test_create_same_name_different_environment_allowed(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Same application name in a different environment is allowed."""
    response = client.post(
        "/api/v1/applications",
        json={
            "name": sample_application["name"],
            "environment": "staging",
        },
    )
    assert response.status_code == 201
    assert response.json()["environment"] == "staging"


def test_create_application_rejects_invalid_data_and_server_fields(client: TestClient) -> None:
    """Invalid environments, URLs, and server-managed fields return 422."""
    bad_env = client.post(
        "/api/v1/applications",
        json={"name": "bad-env", "environment": "qa"},
    )
    assert bad_env.status_code == 422

    bad_url = client.post(
        "/api/v1/applications",
        json={"name": "bad-url", "environment": "development", "base_url": "ftp://invalid"},
    )
    assert bad_url.status_code == 422

    extra_field = client.post(
        "/api/v1/applications",
        json={
            "name": "forged",
            "environment": "production",
            "id": str(uuid.uuid4()),
        },
    )
    assert extra_field.status_code == 422


def test_list_applications_with_pagination(client: TestClient) -> None:
    """GET /api/v1/applications returns paginated items and total count."""
    for name in ("svc-a", "svc-b", "svc-c"):
        resp = client.post(
            "/api/v1/applications",
            json={"name": name, "environment": "development"},
        )
        assert resp.status_code == 201

    page_1 = client.get("/api/v1/applications?skip=0&limit=2")
    assert page_1.status_code == 200
    body_1 = page_1.json()
    assert body_1["total"] == 3
    assert body_1["skip"] == 0
    assert body_1["limit"] == 2
    assert len(body_1["items"]) == 2

    page_2 = client.get("/api/v1/applications?skip=2&limit=2")
    assert page_2.status_code == 200
    assert len(page_2.json()["items"]) == 1


def test_get_application_by_id_and_errors(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """GET /api/v1/applications/{id} handles valid, missing, and invalid UUIDs."""
    app_id = sample_application["id"]
    found = client.get(f"/api/v1/applications/{app_id}")
    assert found.status_code == 200
    assert found.json()["id"] == app_id

    missing = client.get(f"/api/v1/applications/{uuid.uuid4()}")
    assert missing.status_code == 404

    invalid = client.get("/api/v1/applications/not-a-uuid")
    assert invalid.status_code == 422


def test_update_application(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """PUT /api/v1/applications/{id} updates fields and enforces uniqueness."""
    app_id = sample_application["id"]
    other = client.post(
        "/api/v1/applications",
        json={"name": sample_application["name"], "environment": "staging"},
    ).json()

    updated = client.put(
        f"/api/v1/applications/{app_id}",
        json={"description": "Updated description", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated description"
    assert updated.json()["is_active"] is False

    conflict = client.put(
        f"/api/v1/applications/{other['id']}",
        json={"environment": "production"},
    )
    assert conflict.status_code == 409

    null_required = client.put(
        f"/api/v1/applications/{app_id}",
        json={"name": None},
    )
    assert null_required.status_code == 422

    missing = client.put(
        f"/api/v1/applications/{uuid.uuid4()}",
        json={"description": "nope"},
    )
    assert missing.status_code == 404


def test_delete_application_cascades_incidents(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Deleting an application removes it and cascades to linked incidents."""
    app_id = sample_application["id"]
    incident = client.post(
        "/api/v1/incidents",
        json={
            "application_id": app_id,
            "title": "CPU spike",
            "description": "Sustained CPU above 90%.",
            "severity": "high",
        },
    )
    assert incident.status_code == 201
    incident_id = incident.json()["id"]

    deleted = client.delete(f"/api/v1/applications/{app_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/applications/{app_id}").status_code == 404
    assert client.get(f"/api/v1/incidents/{incident_id}").status_code == 404
    assert client.delete(f"/api/v1/applications/{uuid.uuid4()}").status_code == 404
