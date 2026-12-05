"""Integration test for versioned risk disclosure consent."""

from __future__ import annotations

import asyncio
import os
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.content.risk_disclosure import get_disclosure
from smart_api.main import create_app
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
TEST_IDS = [2001, 2002]


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def _settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_user(database_url: str, telegram_id: int, username: str) -> str:
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            user = User(telegram_id=telegram_id, username=username, language="fa")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def _delete_users(database_url: str, telegram_ids: list[int]) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            for telegram_id in telegram_ids:
                await connection.execute(
                    text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                    {"telegram_id": telegram_id},
                )
    finally:
        await engine.dispose()


async def _audit_actions(database_url: str, actor_id: str) -> set[str]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT DISTINCT action FROM audit_log WHERE actor_id = :actor_id"),
                {"actor_id": UUID(actor_id)},
            )
            return {str(row.action) for row in result}
    finally:
        await engine.dispose()


async def _consent_count(database_url: str, user_id: str) -> int:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT count(*) FROM consents WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
            return int(result.scalar_one())
    finally:
        await engine.dispose()


def test_risk_disclosure_consent_flow() -> None:
    database_url = os.environ.get("SMART_DATABASE_URL")
    if not database_url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    asyncio.run(_delete_users(database_url, TEST_IDS))

    user_a_id = asyncio.run(_create_user(database_url, 2001, "consent_a"))
    user_b_id = asyncio.run(_create_user(database_url, 2002, "consent_b"))
    token_a = create_access_token(user_a_id, JWT_SECRET)
    token_b = create_access_token(user_b_id, JWT_SECRET)
    disclosure = get_disclosure("fa")

    app = create_app(_settings(database_url))
    try:
        with TestClient(app) as client:
            current = client.get("/api/v1/consent", headers=_auth(token_a))
            assert current.status_code == 200
            assert current.json()["accepted"] is False
            assert current.json()["version"] == disclosure.version
            assert current.json()["text_hash"] == disclosure.text_hash
            assert "ریسک" in current.json()["text"]

            english = client.get("/api/v1/consent?language=en", headers=_auth(token_a))
            assert english.status_code == 200
            assert "Risk Disclosure" in english.json()["text"]
            assert english.json()["language"] == "en"

            invalid_language = client.get("/api/v1/consent?language=de", headers=_auth(token_a))
            assert invalid_language.status_code == 422

            wrong = client.post(
                "/api/v1/consent",
                headers=_auth(token_a),
                json={
                    "kind": "risk_disclosure",
                    "version": "0.0.0",
                    "language": "fa",
                    "text_hash": disclosure.text_hash,
                },
            )
            assert wrong.status_code == 409
            assert wrong.json()["error"]["details"]["current_version"] == disclosure.version

            accepted = client.post(
                "/api/v1/consent",
                headers=_auth(token_a),
                json={
                    "kind": "risk_disclosure",
                    "version": disclosure.version,
                    "language": "fa",
                    "text_hash": disclosure.text_hash,
                },
            )
            assert accepted.status_code == 200
            assert accepted.json()["accepted"] is True
            assert accepted.json()["accepted_at"]

            again = client.post(
                "/api/v1/consent",
                headers=_auth(token_a),
                json={
                    "kind": "risk_disclosure",
                    "version": disclosure.version,
                    "language": "fa",
                    "text_hash": disclosure.text_hash,
                },
            )
            assert again.status_code == 200
            assert again.json()["accepted"] is True

            other_user = client.get("/api/v1/consent", headers=_auth(token_b))
            assert other_user.status_code == 200
            assert other_user.json()["accepted"] is False

            anonymous = client.get("/api/v1/consent")
            assert anonymous.status_code == 401

            actions = asyncio.run(_audit_actions(database_url, user_a_id))
            assert "consent.accepted" in actions
    finally:
        asyncio.run(_delete_users(database_url, TEST_IDS))

    assert asyncio.run(_consent_count(database_url, user_a_id)) == 0
    assert asyncio.run(_consent_count(database_url, user_b_id)) == 0
