"""Broker accounts, encrypted credentials and terminal registry."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship


class BrokerAccount(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "broker_accounts"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        CheckConstraint("broker IN ('aron')", name="broker"),
        CheckConstraint("platform IN ('mt5')", name="platform"),
        CheckConstraint("access_level IN ('investor', 'trade')", name="access_level"),
        CheckConstraint("mode IN ('monitor', 'paper', 'live')", name="mode"),
        CheckConstraint(
            "status IN ('pending', 'connected', 'error', 'disabled')",
            name="status",
        ),
        Index("ix_broker_accounts_user_status", "user_id", "status"),
    )

    broker: Mapped[str] = mapped_column(
        String(16), default="aron", server_default="aron", nullable=False
    )
    platform: Mapped[str] = mapped_column(
        String(8), default="mt5", server_default="mt5", nullable=False
    )
    server: Mapped[str] = mapped_column(String(128), nullable=False)
    login_masked: Mapped[str] = mapped_column(String(64), nullable=False)
    access_level: Mapped[str] = mapped_column(
        String(8), default="investor", server_default="investor", nullable=False
    )
    mode: Mapped[str] = mapped_column(
        String(8), default="monitor", server_default="monitor", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(9), default="pending", server_default="pending", nullable=False
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    credentials: Mapped[list[AccountCredential]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )
    terminal: Mapped[Terminal | None] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
        uselist=False,
    )


class AccountCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "account_credentials"
    __table_args__ = (
        ForeignKeyConstraint(["account_id"], ["broker_accounts.id"], ondelete="CASCADE"),
        CheckConstraint("kind IN ('login', 'password')", name="kind"),
        UniqueConstraint("account_id", "kind", name="uq_account_credentials_kind"),
        Index("ix_account_credentials_account_id", "account_id"),
    )

    account_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    envelope: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )

    account: Mapped[BrokerAccount] = relationship(back_populates="credentials")


class Terminal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "terminals"
    __table_args__ = (
        ForeignKeyConstraint(["account_id"], ["broker_accounts.id"], ondelete="CASCADE"),
        UniqueConstraint("account_id", name="uq_terminals_account_id"),
        CheckConstraint(
            "state IN ('stopped', 'starting', 'running', 'error')",
            name="state",
        ),
        Index("ix_terminals_state", "state"),
    )

    account_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    host_id: Mapped[str] = mapped_column(
        String(64), default="local", server_default="local", nullable=False
    )
    prefix_path: Mapped[str] = mapped_column(String(512), nullable=False)
    state: Mapped[str] = mapped_column(
        String(9), default="stopped", server_default="stopped", nullable=False
    )
    process_id: Mapped[int | None] = mapped_column(Integer)
    container_id: Mapped[str | None] = mapped_column(String(128))
    last_health_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    account: Mapped[BrokerAccount] = relationship(back_populates="terminal")
