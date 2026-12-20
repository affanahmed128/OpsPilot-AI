"""FastAPI application entry point for OpsPilot."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.routes import applications, health, incidents
from app.core.config import settings
from app.core.database import DatabaseNotConfiguredError

logger = logging.getLogger(__name__)

OPENAPI_TAGS = [
    {
        "name": "Health",
        "description": "Service and database readiness checks.",
    },
    {
        "name": "Applications",
        "description": "Register and manage monitored applications.",
    },
    {
        "name": "Incidents",
        "description": "Track, filter, and resolve operational incidents.",
    },
]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=f"{settings.APP_NAME} API",
        description="AI-Powered DevOps Intelligence Platform",
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        openapi_tags=OPENAPI_TAGS,
    )

    # Register API routers
    application.include_router(health.router)
    application.include_router(applications.router)
    application.include_router(incidents.router)

    @application.get("/", tags=["Health"], summary="API root")
    def read_root() -> dict[str, str]:
        """Return basic API metadata and documentation link."""
        return {
            "application": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "running",
            "docs": "/docs",
        }

    @application.exception_handler(DatabaseNotConfiguredError)
    async def database_not_configured_handler(
        request: Request, exc: DatabaseNotConfiguredError
    ) -> JSONResponse:
        """Return 503 when DATABASE_URL has not been configured yet."""
        logger.warning("Database not configured for %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database is not configured."},
        )

    @application.exception_handler(OperationalError)
    async def database_operational_error_handler(
        request: Request, exc: OperationalError
    ) -> JSONResponse:
        """Return 503 when MySQL cannot be reached or drops a connection."""
        logger.exception("Database operational error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database connection error. Please try again later."},
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Return a safe JSON error response for unexpected server errors."""
        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    return application


app = create_app()
