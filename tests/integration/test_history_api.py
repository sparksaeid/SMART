"""Deal history filters, keyset pagination, CSV export and tenant scope."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.user import User
from smart_brokers.types import (
    BrokerAccountInfo,
    BrokerDeal,
    BrokerSide,
    DealEntry,
    DealSource,
)
from smart_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_A = 8801
USER_B = 8802
START = datetime(2026, 12, 1, tzinfo=UTC)
END = datetime(2026, 12, 8, tzinfo=UTC)


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(database_url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": database_url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
            "credential_master_key": "test-master-key",
        }
    )


class FakeValidator:
    async def validate(self, *, login: int, password: str, server: str) -> BrokerAccountInfo:
        return BrokerAccountInfo(
            login=login,
            server=server,
            currency="USD",
            balance=Decimal("1000.00"),
            equity=Decimal("1000.00"),
            margin_used=Decimal("0"),
            free_margin=Decimal("1000.00"),
            leverage=100,
            trade_allowed=False,
            as_of=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
        )


def deals() -> list[BrokerDeal]:
    rows = [
        ("d1", "p1", "EURUSD", BrokerSide.BUY, Decimal("10"), DealSource.SMART, 0),
        ("d2", "p2", "EURUSD", BrokerSide.SELL, Decimal("-5"), DealSource.MANUAL, 1),
        ("d3", "p3", "GBPUSD", BrokerSide.BUY, Decimal("0"), DealSource.SMART, 2),
        ("d4", "p4", "EURUSD", BrokerSide.BUY, Decimal("7"), DealSource.SMART, 3),
        ("d5", "p5", "GBPUSD", BrokerSide.SELL, Decimal("-2"), DealSource.UNKNOWN, 4),
    ]
    return [
        BrokerDeal(
            deal_id=deal_id,
            position_id=position_id,
            symbol=symbol,
            side=side,
            entry=DealEntry.OUT,
            volume=Decimal("0.10"),
            price=Decimal("1.08310"),
            profit=profit,
            closed_at=START + timedelta(days=day),
            commission=Decimal("-0.20"),
            swap=Decimal("0"),
            source=source,
        )
        for deal_id, position_id, symbol, side, profit, source, day in rows
    ]


class FakeHistory:
    def __init__(self) -> None:
        self.rows = deals()

    async def read(self, account_id: UUID, start: datetime, end: datetime) -> list[BrokerDeal]:
        return [row for row in self.rows if start <= row.closed_at < end]


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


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


async def create_user(url: str, telegram_id: int) -> str:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=telegram_id, username=f"history_{telegram_id}", language="en")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return str(user.id)
    finally:
        await engine.dispose()


def prepare(url: str) -> tuple[str, str, IntegrationSettings]:
    upgrade(url)
    asyncio.run(delete_users(url))
    user_a = asyncio.run(create_user(url, USER_A))
    user_b = asyncio.run(create_user(url, USER_B))
    return (
        create_access_token(user_a, JWT_SECRET),
        create_access_token(user_b, JWT_SECRET),
        settings(url),
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_account(client: TestClient, token: str) -> str:
    response = client.post(
        "/api/v1/accounts",
        json={
            "broker": "aron",
            "server": "AronMarkets-Demo",
            "login": 12345678,
            "password": "broker-password",
        },
        headers=auth(token),
    )
    assert response.status_code == 201
    return str(response.json()["id"])


def query(**overrides: Any) -> dict[str, Any]:
    return {
        "start": START.isoformat(),
        "end": END.isoformat(),
        **overrides,
    }


def test_history_filters_and_keyset_pagination() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, _, resolved = prepare(url)
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        history_provider=FakeHistory(),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)
            base = f"/api/v1/accounts/{account_id}/history"

            first = client.get(base, params=query(limit=2), headers=auth(token))
            assert first.status_code == 200
            body = first.json()
            assert [item["deal_id"] for item in body["items"]] == ["d5", "d4"]
            assert body["next_cursor"]

            second = client.get(
                base,
                params=query(limit=2, cursor=body["next_cursor"]),
                headers=auth(token),
            )
            assert [item["deal_id"] for item in second.json()["items"]] == ["d3", "d2"]

            filtered = client.get(
                base,
                params=query(symbol="eurusd", side="buy", result="win", source="smart"),
                headers=auth(token),
            )
            assert [item["deal_id"] for item in filtered.json()["items"]] == ["d4", "d1"]

            assert client.get(f"{base}?cursor=not-a-cursor", headers=auth(token)).status_code == 422
    finally:
        asyncio.run(delete_users(url))


def test_history_export_is_exact_and_tenant_scoped() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, foreign, resolved = prepare(url)
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        history_provider=FakeHistory(),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)
            base = f"/api/v1/accounts/{account_id}/history"

            exported = client.get(f"{base}/export", params=query(), headers=auth(token))
            assert exported.status_code == 200
            assert exported.headers["content-type"].startswith("text/csv")
            lines = exported.content.decode("utf-8-sig").splitlines()
            assert lines[0].startswith("deal_id,position_id,symbol")
            assert len(lines) == 6
            assert lines[1].startswith("d5,p5,GBPUSD,sell")
            assert lines[1].endswith("2026-12-05T00:00:00+00:00")

            foreign_response = client.get(f"{base}/export", params=query(), headers=auth(foreign))
            assert foreign_response.status_code == 404
    finally:
        asyncio.run(delete_users(url))


def test_stats_reconcile_with_the_history_rows() -> None:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    token, foreign, resolved = prepare(url)
    app = create_app(
        resolved,
        account_validator=FakeValidator(),
        history_provider=FakeHistory(),
    )

    try:
        with TestClient(app) as client:
            app.state.redis = None
            account_id = create_account(client, token)
            response = client.get(f"/api/v1/accounts/{account_id}/stats", headers=auth(token))
            assert response.status_code == 200
            body = response.json()
            assert body["total_trades"] == 5
            assert body["wins"] == 2
            assert body["losses"] == 2
            assert body["breakeven"] == 1
            assert body["win_rate"] == "0.4000"
            assert body["profit_factor"] == "2.4286"
            assert body["max_drawdown"] == "5"
            assert body["best_trade"] == "10"
            assert body["worst_trade"] == "-5"
            assert len(body["calendar"]) == 5
            assert sum(Decimal(day["profit"]) for day in body["calendar"]) == Decimal("10")

            assert (
                client.get(
                    f"/api/v1/accounts/{account_id}/stats", headers=auth(foreign)
                ).status_code
                == 404
            )
    finally:
        asyncio.run(delete_users(url))
