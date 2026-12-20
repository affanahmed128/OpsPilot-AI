"""Health check API endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Application health check",
    description="Confirms that the OpsPilot API process is running and responsive.",
)
def health_check() -> dict[str, str]:
    """Return basic application liveness status."""
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }


@router.get(
    "/health/db",
    summary="Database health check",
    description="Checks whether the MySQL database is configured and reachable.",
)
def database_health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify database connectivity with a lightweight SELECT 1 query."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.exception("Database health check failed due to database error.", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        ) from exc

    return {
        "status": "healthy",
        "database": "connected",
    }
