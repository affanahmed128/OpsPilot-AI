"""Pydantic v2 schemas for incident API requests and responses."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.incident import IncidentSeverity, IncidentStatus


def _strip_if_str(value: Any) -> Any:
    """Trim leading and trailing whitespace on string inputs."""
    return value.strip() if isinstance(value, str) else value


class IncidentBase(BaseModel):
    """Shared fields across incident schemas."""

    title: str = Field(..., min_length=1, max_length=200, examples=["High API latency"])
    description: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        examples=["p99 latency exceeded 2 seconds on checkout endpoint."],
    )
    severity: IncidentSeverity = Field(..., examples=[IncidentSeverity.HIGH])
    source: str | None = Field(default=None, max_length=100, examples=["manual"])

    @field_validator("title", "description", "source", mode="before")
    @classmethod
    def strip_strings(cls, value: Any) -> Any:
        return _strip_if_str(value)


class IncidentCreate(IncidentBase):
    """Request schema for creating a new incident linked to an application."""

    # Reject unknown or server-managed fields such as id, created_at, updated_at, resolved_at.
    model_config = ConfigDict(extra="forbid")

    application_id: uuid.UUID
    status: IncidentStatus = Field(default=IncidentStatus.OPEN, examples=[IncidentStatus.OPEN])


class IncidentUpdate(BaseModel):
    """Request schema for updating an existing incident.

    ``application_id`` and server-managed timestamps cannot be modified directly.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=10000)
    severity: IncidentSeverity | None = None
    status: IncidentStatus | None = None
    source: str | None = Field(default=None, max_length=100)

    @field_validator("title", "description", "source", mode="before")
    @classmethod
    def strip_strings(cls, value: Any) -> Any:
        return _strip_if_str(value)

    @field_validator("title", "description", "severity", "status")
    @classmethod
    def reject_null_for_required_fields(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Field cannot be null.")
        return value


class IncidentResponse(IncidentBase):
    """Response schema serialized from the Incident SQLAlchemy model."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    status: IncidentStatus
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class IncidentListResponse(BaseModel):
    """Paginated response schema for listing incidents."""

    items: list[IncidentResponse]
    total: int
    skip: int
    limit: int
