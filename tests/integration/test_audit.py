"""Audit entries are redacted and the table is append-only."""

from __future__ import annotations

import asyncio
import os
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from smart_api.audit import write_audit
from smart_api.models.user import User
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TEST_ID = 5001


async def _create_user(database_url: str) -> str:
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = User(telegram_id=TEST_ID, username="audit_user", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def _delete_user(database_url: str) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": TEST_ID},
            )
    finally:
        await engine.dispose()


def test_audit_is_redacted_and_append_only() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    asyncio.run(_delete_user(database_url))

    user_id = asyncio.run(_create_user(database_url))

    async def seed() -> tuple[UUID, dict[str, Any]]:
        engine = create_async_engine(database_url, poolclass=NullPool)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as session:
                entry = await write_audit(
                    session,
                    actor_id=UUID(user_id),
                    action="test.append",
                    entity="user",
                    entity_id=user_id,
                    diff={
                        "token": "secret-token-value",
                        "nested": {"password": "hunter2"},
                        "note": "api_key=sk-abcdefghijklmnopqrstuvwx",
                    },
                )
                await session.commit()
                await session.refresh(entry)
                return entry.id, dict(entry.diff)
        finally:
            await engine.dispose()

    entry_id, diff = asyncio.run(seed())
    assert diff["token"] == "[REDACTED]"
    assert diff["nested"]["password"] == "[REDACTED]"
    assert "sk-" not in str(diff["note"])

    async def tamper() -> None:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                with pytest.raises(DBAPIError):
                    await connection.execute(
                        text("UPDATE audit_log SET action = 'tampered' WHERE id = :id"),
                        {"id": entry_id},
                    )
                await connection.rollback()

            async with engine.connect() as connection:
                with pytest.raises(DBAPIError):
                    await connection.execute(
                        text("DELETE FROM audit_log WHERE id = :id"),
                        {"id": entry_id},
                    )
                await connection.rollback()

            async with engine.connect() as connection:
                result = await connection.execute(
                    text("SELECT action FROM audit_log WHERE id = :id"),
                    {"id": entry_id},
                )
                assert result.scalar_one() == "test.append"
        finally:
            await engine.dispose()

    try:
        asyncio.run(tamper())
    finally:
        asyncio.run(_delete_user(database_url))
