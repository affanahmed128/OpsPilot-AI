"""Business logic and database operations for monitored applications."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.application import Application
from app.schemas.application import ApplicationCreate, ApplicationUpdate


class ApplicationNotFoundError(LookupError):
    """Raised when an application with the requested ID does not exist."""


class DuplicateApplicationError(ValueError):
    """Raised when an application with the same name and environment already exists."""


def _get_by_name_and_environment(
    db: Session,
    name: str,
    environment: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> Application | None:
    """Look up an application by its unique (name, environment) pair."""
    stmt = select(Application).where(
        Application.name == name,
        Application.environment == environment,
    )
    if exclude_id is not None:
        stmt = stmt.where(Application.id != exclude_id)
    return db.scalar(stmt)


def create_application(db: Session, payload: ApplicationCreate) -> Application:
    """Register a new monitored application."""
    env_value = payload.environment.value
    if _get_by_name_and_environment(db, payload.name, env_value) is not None:
        raise DuplicateApplicationError(
            f"Application '{payload.name}' already exists in environment '{env_value}'."
        )

    application = Application(
        name=payload.name,
        description=payload.description,
        environment=env_value,
        base_url=payload.base_url,
        is_active=payload.is_active,
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError as exc:
        # Guard against concurrent requests racing past the pre-check.
        db.rollback()
        raise DuplicateApplicationError(
            f"Application '{payload.name}' already exists in environment '{env_value}'."
        ) from exc

    db.refresh(application)
    return application


def list_applications(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Application], int]:
    """Return a paginated list of applications and the total count."""
    total = db.scalar(select(func.count()).select_from(Application)) or 0
    stmt = (
        select(Application)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .offset(skip)
        .limit(limit)
    )
    items = list(db.scalars(stmt).all())
    return items, total


def get_application_by_id(db: Session, application_id: uuid.UUID) -> Application:
    """Fetch a single application by UUID or raise ApplicationNotFoundError."""
    application = db.get(Application, application_id)
    if application is None:
        raise ApplicationNotFoundError(f"Application '{application_id}' was not found.")
    return application


def update_application(
    db: Session,
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
) -> Application:
    """Update fields on an existing application."""
    application = get_application_by_id(db, application_id)
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        return application

    if "environment" in update_data:
        update_data["environment"] = update_data["environment"].value

    target_name = update_data.get("name", application.name)
    target_env = update_data.get("environment", application.environment)
    if (
        ("name" in update_data or "environment" in update_data)
        and _get_by_name_and_environment(db, target_name, target_env, exclude_id=application.id)
        is not None
    ):
        raise DuplicateApplicationError(
            f"Application '{target_name}' already exists in environment '{target_env}'."
        )

    for field, value in update_data.items():
        setattr(application, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateApplicationError(
            f"Application '{target_name}' already exists in environment '{target_env}'."
        ) from exc

    db.refresh(application)
    return application


def delete_application(db: Session, application_id: uuid.UUID) -> None:
    """Delete an application (and its linked incidents via cascade)."""
    application = get_application_by_id(db, application_id)
    db.delete(application)
    db.commit()
