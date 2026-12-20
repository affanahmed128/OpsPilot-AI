"""Business logic and database operations for operational incidents."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.services.application_service import get_application_by_id

# Valid lifecycle transitions for an incident.
# Resolved incidents must be reopened via "investigating" rather than jumping back to "open".
ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    IncidentStatus.OPEN.value: {
        IncidentStatus.OPEN.value,
        IncidentStatus.INVESTIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.INVESTIGATING.value: {
        IncidentStatus.OPEN.value,
        IncidentStatus.INVESTIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.RESOLVED.value: {
        IncidentStatus.RESOLVED.value,
        IncidentStatus.INVESTIGATING.value,
    },
}


class IncidentNotFoundError(LookupError):
    """Raised when an incident with the requested ID does not exist."""


class InvalidStatusTransitionError(ValueError):
    """Raised when an incident status change violates lifecycle rules."""


def _utc_now() -> datetime:
    """Return the current UTC-aware timestamp."""
    return datetime.now(UTC)


def create_incident(db: Session, payload: IncidentCreate) -> Incident:
    """Create a new incident linked to an existing application."""
    # Ensures a clear ApplicationNotFoundError before attempting insert.
    get_application_by_id(db, payload.application_id)

    status_value = payload.status.value
    resolved_at = _utc_now() if status_value == IncidentStatus.RESOLVED.value else None

    incident = Incident(
        application_id=payload.application_id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity.value,
        status=status_value,
        source=payload.source,
        resolved_at=resolved_at,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


def list_incidents(
    db: Session,
    *,
    application_id: uuid.UUID | None = None,
    severity: IncidentSeverity | None = None,
    incident_status: IncidentStatus | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Incident], int]:
    """Return a paginated, optionally filtered list of incidents and total count."""
    filters = []
    if application_id is not None:
        filters.append(Incident.application_id == application_id)
    if severity is not None:
        filters.append(Incident.severity == severity.value)
    if incident_status is not None:
        filters.append(Incident.status == incident_status.value)

    count_stmt = select(func.count()).select_from(Incident)
    items_stmt = select(Incident)
    if filters:
        count_stmt = count_stmt.where(*filters)
        items_stmt = items_stmt.where(*filters)

    total = db.scalar(count_stmt) or 0
    items_stmt = (
        items_stmt.order_by(Incident.created_at.desc(), Incident.id.desc())
        .offset(skip)
        .limit(limit)
    )
    items = list(db.scalars(items_stmt).all())
    return items, total


def get_incident_by_id(db: Session, incident_id: uuid.UUID) -> Incident:
    """Fetch a single incident by UUID or raise IncidentNotFoundError."""
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise IncidentNotFoundError(f"Incident '{incident_id}' was not found.")
    return incident


def update_incident(
    db: Session,
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
) -> Incident:
    """Update fields on an existing incident and maintain ``resolved_at``."""
    incident = get_incident_by_id(db, incident_id)
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        return incident

    if "severity" in update_data:
        update_data["severity"] = update_data["severity"].value

    if "status" in update_data:
        new_status = update_data["status"].value
        current_status = incident.status
        allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
        if new_status not in allowed:
            raise InvalidStatusTransitionError(
                f"Cannot transition incident status from '{current_status}' to '{new_status}'."
            )
        update_data["status"] = new_status

        if new_status == IncidentStatus.RESOLVED.value and current_status != IncidentStatus.RESOLVED.value:
            incident.resolved_at = _utc_now()
        elif new_status != IncidentStatus.RESOLVED.value and current_status == IncidentStatus.RESOLVED.value:
            incident.resolved_at = None

    for field, value in update_data.items():
        setattr(incident, field, value)

    db.commit()
    db.refresh(incident)
    return incident


def delete_incident(db: Session, incident_id: uuid.UUID) -> None:
    """Delete an incident by UUID."""
    incident = get_incident_by_id(db, incident_id)
    db.delete(incident)
    db.commit()
