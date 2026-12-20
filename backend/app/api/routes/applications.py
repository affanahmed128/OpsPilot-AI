"""REST API endpoints for managing monitored applications."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.application import (
    ApplicationCreate,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationUpdate,
)
from app.services import application_service
from app.services.application_service import (
    ApplicationNotFoundError,
    DuplicateApplicationError,
)

router = APIRouter(prefix="/api/v1/applications", tags=["Applications"])


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an application",
    description="Registers a new monitored application in OpsPilot.",
)
def create_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Create a new application record."""
    try:
        application = application_service.create_application(db, payload)
    except DuplicateApplicationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApplicationResponse.model_validate(application)


@router.get(
    "",
    response_model=ApplicationListResponse,
    summary="List applications",
    description="Retrieves registered applications with offset/limit pagination.",
)
def list_applications(
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return."),
    db: Session = Depends(get_db),
) -> ApplicationListResponse:
    """Return a paginated list of monitored applications."""
    items, total = application_service.list_applications(db, skip=skip, limit=limit)
    return ApplicationListResponse(
        items=[ApplicationResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Get application by ID",
    description="Retrieves a single monitored application by its UUID.",
)
def get_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Retrieve one application by UUID."""
    try:
        application = application_service.get_application_by_id(db, application_id)
    except ApplicationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ApplicationResponse.model_validate(application)


@router.put(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Update an application",
    description="Updates fields on an existing monitored application.",
)
def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Update an existing application record."""
    try:
        application = application_service.update_application(db, application_id, payload)
    except ApplicationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateApplicationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApplicationResponse.model_validate(application)


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an application",
    description="Deletes a monitored application and cascades deletion to its incidents.",
)
def delete_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    """Delete an application by UUID."""
    try:
        application_service.delete_application(db, application_id)
    except ApplicationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
