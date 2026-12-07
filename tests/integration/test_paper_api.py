"""Paper controls: idempotence, tenant isolation and read-time localization."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.consent import Consent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 7211
USER_B = 7212
SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["lookback"],
    "properties": {"lookback": {"type": "integer", "minimum": 1, "default": 20}},
}


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def seed_strategy(url: str, key: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = Strategy(key=key, name="Paper API", description="Paper API test.")
            session.add(strategy)
            await session.flush()
            session.add(
                StrategyVersion(
                    strategy_id=strategy.id,
                    version="1.0.0",
                    status="published",
                    published_at=datetime(2026, 12, 7, 12, 0, tzinfo=UTC),
                    changelog_en="Initial.",
                    changelog_fa="اولیه.",
                    params_schema=SCHEMA,
                    defaults={"lookback": 20},
                    min_engine_version="1.0.0",
                    content_hash="sha256:" + "b" * 64,
                )
            )
            await session.commit()
    finally:
        await engine.dispose()


async def create_user(url: str, telegram_id: int) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=telegram_id, username=f"paper_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


async def delete_users(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id IN (:a, :b)"),
                {"a": USER_A, "b": USER_B},
            )
    finally:
        await engine.dispose()


def prepare(url: str) -> tuple[str, str, str]:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    asyncio.run(delete_users(url))
    key = f"paper_{uuid4().hex[:8]}"
    asyncio.run(seed_strategy(url, key))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return key, create_access_token(user_a, JWT_SECRET), create_access_token(user_b, JWT_SECRET)


def payload(key: str) -> dict[str, Any]:
    return {
        "strategy_key": key,
        "version": "1.0.0",
        "params": {"lookback": 20},
        "symbols": ["eurusd"],
        "timeframe": "M15",
    }


def test_controls_are_idempotent_and_events_localize() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, other = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            assert created.status_code == 201
            body = created.json()
            instance_id = body["id"]
            assert (body["mode"], body["paper_status"]) == ("paper", "stopped")
            assert body["virtual_balance"] == "10000.00000000"

            started = client.post(f"/api/v1/instances/{instance_id}/start", headers=auth(token))
            assert started.status_code == 200
            first = started.json()
            assert (first["paper_status"], first["status"]) == ("running", "active")
            assert first["paper_started_at"] is not None

            again = client.post(f"/api/v1/instances/{instance_id}/start", headers=auth(token))
            assert again.status_code == 200
            assert again.json()["paper_started_at"] == first["paper_started_at"]

            paused = client.post(f"/api/v1/instances/{instance_id}/pause", headers=auth(token))
            assert paused.json()["paper_status"] == "paused"
            assert (
                client.post(f"/api/v1/instances/{instance_id}/pause", headers=auth(token)).json()[
                    "paper_status"
                ]
                == "paused"
            )

            stopped = client.post(f"/api/v1/instances/{instance_id}/stop", headers=auth(token))
            assert stopped.json()["paper_status"] == "stopped"
            assert (
                client.post(f"/api/v1/instances/{instance_id}/stop", headers=auth(token)).json()[
                    "paper_status"
                ]
                == "stopped"
            )
            invalid = client.post(f"/api/v1/instances/{instance_id}/pause", headers=auth(token))
            assert invalid.status_code == 409

            english = client.get(
                f"/api/v1/instances/{instance_id}/events?language=en", headers=auth(token)
            )
            assert english.status_code == 200
            items = english.json()["items"]
            assert [item["type"] for item in items] == ["stopped", "paused", "started"]
            assert items[0]["message"] == "Paper run stopped"

            persian = client.get(
                f"/api/v1/instances/{instance_id}/events?language=fa", headers=auth(token)
            )
            assert persian.json()["items"][0]["message"] == "اجرای آزمایشی پایان یافت"

            foreign = client.post(f"/api/v1/instances/{instance_id}/start", headers=auth(other))
            assert foreign.status_code == 404
            foreign_events = client.get(
                f"/api/v1/instances/{instance_id}/events", headers=auth(other)
            )
            assert foreign_events.status_code == 404
    finally:
        asyncio.run(delete_users(url))


def test_stopped_instance_cannot_pause_and_events_stay_private() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, _ = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            instance_id = created.json()["id"]
            assert (
                client.post(
                    f"/api/v1/instances/{instance_id}/pause", headers=auth(token)
                ).status_code
                == 409
            )
            events = client.get(f"/api/v1/instances/{instance_id}/events", headers=auth(token))
            assert events.json()["items"] == []
    finally:
        asyncio.run(delete_users(url))


async def grant_eligibility(url: str, instance_id: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = await session.scalar(select(User).where(User.telegram_id == USER_A))
            instance = await session.get(StrategyInstance, instance_id)
            assert user is not None and instance is not None
            instance.paper_run_seconds = Decimal("691200")
            session.add(
                Consent(
                    user_id=user.id,
                    kind="risk_disclosure",
                    version="1.0",
                    text_hash="a" * 64,
                    language="en",
                )
            )
            await session.commit()
    finally:
        await engine.dispose()


def test_live_eligibility_requires_days_checklist_and_risk() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    key, token, other = prepare(url)

    try:
        with TestClient(create_app(settings(url))) as client:
            created = client.post("/api/v1/instances", json=payload(key), headers=auth(token))
            instance_id = created.json()["id"]
            path = f"/api/v1/instances/{instance_id}/live-eligibility"

            fresh = client.get(path, headers=auth(token))
            assert fresh.status_code == 200
            assert fresh.json()["eligible"] is False
            assert fresh.json()["remaining_days"] == 7
            assert fresh.json()["missing_items"] == [
                "paper_days",
                "checklist",
                "risk_disclosure",
            ]

            outdated = client.post(
                f"/api/v1/instances/{instance_id}/live-checklist",
                json={"version": "0", "accepted": True},
                headers=auth(token),
            )
            assert outdated.status_code == 409

            accepted = client.post(
                f"/api/v1/instances/{instance_id}/live-checklist",
                json={"version": "1", "accepted": True},
                headers=auth(token),
            )
            assert accepted.status_code == 200
            assert accepted.json()["checklist_accepted"] is True
            assert accepted.json()["missing_items"] == ["paper_days", "risk_disclosure"]

            asyncio.run(grant_eligibility(url, instance_id))
            eligible = client.get(path, headers=auth(token))
            assert eligible.json()["eligible"] is True
            assert eligible.json()["paper_days"] == 8
            assert eligible.json()["missing_items"] == []
            assert len(eligible.json()["checklist"]) == 4

            foreign = client.get(path, headers=auth(other))
            assert foreign.status_code == 404
    finally:
        asyncio.run(delete_users(url))
