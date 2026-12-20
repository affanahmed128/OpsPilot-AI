"""REST API endpoints for managing operational incidents."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.incident import IncidentSeverity, IncidentStatus
from app.schemas.incident import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentUpdate,
)
from app.services import incident_service
from app.services.application_service import ApplicationNotFoundError
from app.services.incident_service import (
    IncidentNotFoundError,
    InvalidStatusTransitionError,
)

router = APIRouter(prefix="/api/v1/incidents", tags=["Incidents"])


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Create an incident",
    description="Creates a new incident associated with an existing application.",
)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
) -> IncidentResponse:
    """Create a new incident record."""
    try:
        incident = incident_service.create_incident(db, payload)
    except ApplicationNotFoundError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return IncidentResponse.model_validate(incident)


@router.get(
    "",
    response_model=IncidentListResponse,
    summary="List incidents",
    description="Retrieves incidents with optional filtering and offset/limit pagination.",
)
def list_incidents(
    application_id: uuid.UUID | None = Query(
        default=None,
        description="Filter by application UUID.",
    ),
    severity: IncidentSeverity | None = Query(
        default=None,
        description="Filter by incident severity.",
    ),
    status: IncidentStatus | None = Query(
        default=None,
        description="Filter by incident status.",
    ),
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return."),
    db: Session = Depends(get_db),
) -> IncidentListResponse:
    """Return a paginated, filtered list of incidents."""
    items, total = incident_service.list_incidents(
        db,
        application_id=application_id,
        severity=severity,
        incident_status=status,
        skip=skip,
        limit=limit,
    )
    return IncidentListResponse(
        items=[IncidentResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Get incident by ID",
    description="Retrieves details of a single incident by its UUID.",
)
def get_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> IncidentResponse:
    """Retrieve one incident by UUID."""
    try:
        incident = incident_service.get_incident_by_id(db, incident_id)
    except IncidentNotFoundError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return IncidentResponse.model_validate(incident)


@router.put(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Update an incident",
    description="Updates an incident and manages ``resolved_at`` on status transitions.",
)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
) -> IncidentResponse:
    """Update an existing incident record."""
    try:
        incident = incident_service.update_incident(db, incident_id, payload)
    except IncidentNotFoundError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidStatusTransitionError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return IncidentResponse.model_validate(incident)


@router.delete(
    "/{incident_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Delete an incident",
    description="Deletes an incident by its UUID.",
)
def delete_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    """Delete an incident by UUID."""
    try:
        incident_service.delete_incident(db, incident_id)
    except IncidentNotFoundError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
