"""Tests for Incident CRUD, filtering, and lifecycle status transitions."""

import uuid
from typing import Any

from fastapi.testclient import TestClient


def test_create_incident(client: TestClient, sample_application: dict[str, Any]) -> None:
    """POST /api/v1/incidents creates an incident linked to an existing app."""
    response = client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "High API latency",
            "description": "p99 response time exceeded 2s.",
            "severity": "high",
            "source": "manual",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert uuid.UUID(data["id"])
    assert data["application_id"] == sample_application["id"]
    assert data["status"] == "open"
    assert data["resolved_at"] is None


def test_create_incident_with_invalid_application_reference_returns_404(
    client: TestClient,
) -> None:
    """Creating an incident for a nonexistent application returns 404."""
    response = client.post(
        "/api/v1/incidents",
        json={
            "application_id": str(uuid.uuid4()),
            "title": "Orphan incident",
            "description": "No parent app exists.",
            "severity": "low",
        },
    )
    assert response.status_code == 404


def test_create_incident_rejects_resolved_at_and_invalid_severity(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Server-managed fields and invalid enums are rejected with 422."""
    bad_severity = client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "Bad severity",
            "description": "Invalid enum value.",
            "severity": "urgent",
        },
    )
    assert bad_severity.status_code == 422

    forged_resolved_at = client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "Forged timestamp",
            "description": "Should be rejected.",
            "severity": "medium",
            "resolved_at": "2026-01-01T00:00:00Z",
        },
    )
    assert forged_resolved_at.status_code == 422


def test_list_incidents_filtering_and_pagination(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """GET /api/v1/incidents filters by application_id, severity, and status."""
    other_app = client.post(
        "/api/v1/applications",
        json={"name": "auth-api", "environment": "staging"},
    ).json()

    client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "Latency spike",
            "description": "Checkout endpoint slow.",
            "severity": "high",
            "status": "open",
        },
    )
    client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "OOM risk",
            "description": "Container memory nearing limit.",
            "severity": "critical",
            "status": "investigating",
        },
    )
    client.post(
        "/api/v1/incidents",
        json={
            "application_id": other_app["id"],
            "title": "Token timeouts",
            "description": "504 errors on auth.",
            "severity": "high",
            "status": "open",
        },
    )

    by_app = client.get(f"/api/v1/incidents?application_id={sample_application['id']}")
    assert by_app.status_code == 200
    assert by_app.json()["total"] == 2

    by_severity = client.get("/api/v1/incidents?severity=high")
    assert by_severity.status_code == 200
    assert by_severity.json()["total"] == 2

    by_status = client.get("/api/v1/incidents?status=investigating")
    assert by_status.status_code == 200
    assert by_status.json()["total"] == 1

    combined = client.get(
        f"/api/v1/incidents?application_id={sample_application['id']}"
        "&severity=critical&status=investigating"
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1

    paged = client.get("/api/v1/incidents?skip=0&limit=2")
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert len(paged.json()["items"]) == 2


def test_incident_status_transitions_and_resolved_at(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Resolving sets resolved_at, invalid transitions return 409, reopening clears it."""
    created = client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "5xx burst",
            "description": "Spike in server errors.",
            "severity": "critical",
        },
    ).json()
    incident_id = created["id"]
    assert created["resolved_at"] is None

    # open -> investigating
    investigating = client.put(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "investigating"},
    )
    assert investigating.status_code == 200
    assert investigating.json()["status"] == "investigating"
    assert investigating.json()["resolved_at"] is None

    # investigating -> resolved (sets resolved_at)
    resolved = client.put(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200
    first_resolved_at = resolved.json()["resolved_at"]
    assert first_resolved_at is not None

    # resolved -> resolved (preserves original resolved_at)
    still_resolved = client.put(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "resolved", "title": "5xx burst (mitigated)"},
    )
    assert still_resolved.status_code == 200
    assert still_resolved.json()["resolved_at"] == first_resolved_at

    # resolved -> open (disallowed transition)
    invalid = client.put(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "open"},
    )
    assert invalid.status_code == 409

    # resolved -> investigating (reopen clears resolved_at)
    reopened = client.put(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "investigating"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None


def test_incident_not_found_and_delete(
    client: TestClient,
    sample_application: dict[str, Any],
) -> None:
    """Missing/invalid UUIDs return 404/422 and DELETE removes an incident."""
    missing_id = uuid.uuid4()
    assert client.get(f"/api/v1/incidents/{missing_id}").status_code == 404
    assert client.put(f"/api/v1/incidents/{missing_id}", json={"title": "x"}).status_code == 404
    assert client.delete(f"/api/v1/incidents/{missing_id}").status_code == 404
    assert client.get("/api/v1/incidents/bad-uuid").status_code == 422

    created = client.post(
        "/api/v1/incidents",
        json={
            "application_id": sample_application["id"],
            "title": "Temp incident",
            "description": "Will be deleted.",
            "severity": "low",
        },
    ).json()
    incident_id = created["id"]

    assert client.delete(f"/api/v1/incidents/{incident_id}").status_code == 204
    assert client.get(f"/api/v1/incidents/{incident_id}").status_code == 404
