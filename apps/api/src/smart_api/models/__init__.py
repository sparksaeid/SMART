"""SQLAlchemy models; importing this module registers every table for Alembic."""

from __future__ import annotations

from smart_core.db import Base

from smart_api.models.consent import Consent
from smart_api.models.user import User

__all__ = ["Base", "Consent", "User"]
