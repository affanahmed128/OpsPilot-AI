"""Pydantic v2 schemas for application API requests and responses."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, field_validator

from app.models.application import Environment

_HTTP_URL_ADAPTER = TypeAdapter(HttpUrl)


def _strip_if_str(value: Any) -> Any:
    """Trim leading and trailing whitespace on string inputs."""
    return value.strip() if isinstance(value, str) else value


def _validate_http_url(value: str | None) -> str | None:
    """Validate that a non-empty base URL is a valid HTTP or HTTPS URL."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    # Return the validated URL as a plain str so SQLAlchemy/PyMySQL binds it cleanly.
    return str(_HTTP_URL_ADAPTER.validate_python(cleaned))


class ApplicationBase(BaseModel):
    """Shared fields across application schemas."""

    name: str = Field(..., min_length=1, max_length=150, examples=["payments-api"])
    description: str | None = Field(
        default=None,
        max_length=5000,
        examples=["Handles checkout and billing transactions."],
    )
    environment: Environment = Field(..., examples=[Environment.PRODUCTION])
    base_url: str | None = Field(
        default=None,
        max_length=500,
        examples=["https://payments.example.com"],
    )

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: Any) -> Any:
        return _strip_if_str(value)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        return _validate_http_url(value)


class ApplicationCreate(ApplicationBase):
    """Request schema for registering a new monitored application."""

    # Reject unknown or server-managed fields such as id, created_at, updated_at.
    model_config = ConfigDict(extra="forbid")

    is_active: bool = Field(default=True, examples=[True])


class ApplicationUpdate(BaseModel):
    """Request schema for updating an existing monitored application."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    environment: Environment | None = None
    base_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: Any) -> Any:
        return _strip_if_str(value)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        return _validate_http_url(value)

    @field_validator("name", "environment", "is_active")
    @classmethod
    def reject_null_for_required_fields(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Field cannot be null.")
        return value


class ApplicationResponse(ApplicationBase):
    """Response schema serialized from the Application SQLAlchemy model."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ApplicationListResponse(BaseModel):
    """Paginated response schema for listing applications."""

    items: list[ApplicationResponse]
    total: int
    skip: int
    limit: int
