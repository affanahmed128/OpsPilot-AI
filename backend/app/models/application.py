"""SQLAlchemy 2.0 ORM model for monitored applications."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.incident import Incident


def _utc_now() -> datetime:
    """Return the current UTC-aware timestamp."""
    return datetime.now(UTC)


class Environment(StrEnum):
    """Allowed deployment environments for a monitored application."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Application(Base):
    """Represents a monitored application registered in OpsPilot."""

    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("name", "environment", name="uq_applications_name_environment"),
        CheckConstraint(
            "environment IN ('development', 'staging', 'production')",
            name="valid_environment",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    environment: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )
    base_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=sa.true(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # One-to-many relationship: deleting an application deletes its incidents.
    incidents: Mapped[list[Incident]] = relationship(
        "Incident",
        back_populates="application",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<Application id={self.id} name={self.name!r} "
            f"environment={self.environment!r} is_active={self.is_active}>"
        )
