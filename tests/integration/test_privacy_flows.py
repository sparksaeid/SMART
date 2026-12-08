"""Export is complete and deletion purges credentials/terminals."""

from __future__ import annotations

import asyncio
import io
import json
import os
import zipfile
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from smart_api.auth.jwt import create_access_token
from smart_api.main import create_app
from smart_api.models.account import AccountCredential, BrokerAccount, Terminal
from smart_api.models.audit import AuditLog
from smart_api.models.backtest import BacktestRun
from smart_api.models.consent import Consent
from smart_api.models.notification import Notification
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_core.config import Settings
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

JWT_SECRET = "s" * 32
BOT_TOKEN = "123456:test-token"
USER_ID = 9601
OTHER_ID = 9602
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class IntegrationSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(url: str) -> IntegrationSettings:
    return IntegrationSettings.model_validate(
        {
            "app_env": "dev",
            "database_url": url,
            "jwt_secret": JWT_SECRET,
            "telegram_bot_token": BOT_TOKEN,
        }
    )


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


async def cleanup(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.execute(delete(User).where(User.telegram_id.in_((USER_ID, OTHER_ID))))
            await session.commit()
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[str, str, str, str, str]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            owner = User(
                telegram_id=USER_ID,
                username="privacy_owner",
                language="en",
                timezone="UTC",
            )
            other = User(
                telegram_id=OTHER_ID,
                username="privacy_other",
                language="en",
            )
            strategy = Strategy(
                key=f"privacy_{uuid4().hex[:8]}",
                name="Privacy",
                description="Privacy.",
            )
            session.add_all([owner, other, strategy])
            await session.flush()
            version = StrategyVersion(
                strategy_id=strategy.id,
                version="1.0.0",
                status="published",
                published_at=NOW,
                changelog_en="Initial.",
                changelog_fa="اولیه.",
                params_schema={"type": "object", "properties": {}},
                defaults={},
                min_engine_version="1.0.0",
                content_hash="sha256:" + "a" * 64,
            )
            session.add(version)
            await session.flush()
            instance = StrategyInstance(
                user_id=owner.id,
                strategy_version_id=version.id,
                name="Privacy EURUSD",
                params={},
                symbols=["EURUSD"],
                timeframe="M15",
                status="active",
                paper_status="paused",
            )
            session.add(instance)
            await session.flush()
            session.add(
                BacktestRun(
                    user_id=owner.id,
                    strategy_instance_id=instance.id,
                    status="done",
                    summary={"net_profit": "12"},
                )
            )
            account = BrokerAccount(
                user_id=owner.id,
                server="Aron-Demo",
                login_masked="****1111",
                status="connected",
            )
            foreign = BrokerAccount(
                user_id=other.id,
                server="Aron-Demo",
                login_masked="****2222",
                status="connected",
            )
            session.add_all([account, foreign])
            await session.flush()
            session.add(
                AccountCredential(
                    account_id=account.id,
                    kind="password",
                    envelope={"v": 1, "data": "ciphertext-secret"},
                )
            )
            session.add(
                Terminal(
                    account_id=account.id,
                    prefix_path="mt5/privacy",
                    state="running",
                )
            )
            session.add_all(
                [
                    Consent(
                        user_id=owner.id,
                        kind="risk_disclosure",
                        version="1.0.0",
                        language="en",
                        text_hash="b" * 64,
                        accepted_at=NOW,
                    ),
                    Notification(
                        user_id=owner.id,
                        type="position_opened",
                        payload={"symbol": "EURUSD"},
                    ),
                ]
            )
            await session.commit()
            return (
                create_access_token(str(owner.id), JWT_SECRET),
                create_access_token(str(other.id), JWT_SECRET),
                str(account.id),
                str(owner.id),
                str(other.id),
            )
    finally:
        await engine.dispose()


async def counts(url: str, account_id: str, owner_id: str, other_id: str) -> dict[str, int]:
    account_uuid = UUID(account_id)
    owner_uuid = UUID(owner_id)
    other_uuid = UUID(other_id)
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            result = {}
            for name, statement in (
                (
                    "accounts",
                    select(func.count())
                    .select_from(BrokerAccount)
                    .where(BrokerAccount.user_id == owner_uuid),
                ),
                (
                    "credentials",
                    select(func.count())
                    .select_from(AccountCredential)
                    .where(AccountCredential.account_id == account_uuid),
                ),
                (
                    "terminals",
                    select(func.count())
                    .select_from(Terminal)
                    .where(Terminal.account_id == account_uuid),
                ),
                (
                    "instances",
                    select(func.count())
                    .select_from(StrategyInstance)
                    .where(StrategyInstance.user_id == owner_uuid),
                ),
                (
                    "backtests",
                    select(func.count())
                    .select_from(BacktestRun)
                    .where(BacktestRun.user_id == owner_uuid),
                ),
                (
                    "notifications",
                    select(func.count())
                    .select_from(Notification)
                    .where(Notification.user_id == owner_uuid),
                ),
                (
                    "consents",
                    select(func.count()).select_from(Consent).where(Consent.user_id == owner_uuid),
                ),
            ):
                result[name] = int(await session.scalar(statement) or 0)
            user = await session.scalar(select(User).where(User.telegram_id == USER_ID))
            result["user_status"] = 1 if user and user.status == "deleted" else 0
            result["foreign"] = int(
                await session.scalar(
                    select(func.count())
                    .select_from(BrokerAccount)
                    .where(BrokerAccount.user_id == other_uuid)
                )
                or 0
            )
            result["audit"] = int(
                await session.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(
                        AuditLog.action == "account.deleted",
                        AuditLog.entity_id == owner_id,
                    )
                )
                or 0
            )
            return result
    finally:
        await engine.dispose()


async def audit_rows(url: str) -> list[AuditLog]:
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return list(
                (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "account.deleted")
                    )
                ).all()
            )
    finally:
        await engine.dispose()


class FakeTerminator:
    def __init__(self) -> None:
        self.stopped: list[str] = []

    def stop(self, account_id: str) -> None:
        self.stopped.append(account_id)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_export_is_complete_and_delete_purges_private_data() -> None:
    url = database_url()
    upgrade(url)
    asyncio.run(cleanup(url))
    token, other_token, account_id, owner_id, other_id = asyncio.run(seed(url))
    terminator = FakeTerminator()

    try:
        with TestClient(create_app(settings(url), account_terminator=terminator)) as client:
            exported = client.post(
                "/api/v1/me/export",
                json={"format": "json"},
                headers=auth(token),
            )
            assert exported.status_code == 200
            payload = json.loads(exported.text)
            assert payload["accounts"][0]["login_masked"] == "****1111"
            assert payload["instances"][0]["strategy_key"].startswith("privacy_")
            assert payload["backtests"][0]["summary"] == {"net_profit": "12"}
            rendered = exported.text.lower()
            for secret in ("ciphertext", "envelope", "password", "2222"):
                assert secret not in rendered

            archive_response = client.post(
                "/api/v1/me/export",
                json={"format": "csv"},
                headers=auth(token),
            )
            with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
                assert {"accounts.csv", "instances.csv", "backtests.csv", "limits.csv"} <= set(
                    archive.namelist()
                )
                assert "****1111" in archive.read("accounts.csv").decode("utf-8-sig")
                assert "ciphertext" not in archive.read("accounts.csv").decode("utf-8-sig")

            deleted = client.request(
                "DELETE",
                "/api/v1/me",
                json={"confirm": "DELETE"},
                headers=auth(token),
            )
            assert deleted.status_code == 204
            assert terminator.stopped == [account_id]
            assert client.get("/api/v1/me", headers=auth(other_token)).status_code == 200

        state = asyncio.run(counts(url, account_id, owner_id, other_id))
        assert state["accounts"] == 0
        assert state["credentials"] == 0
        assert state["terminals"] == 0
        assert state["instances"] == 0
        assert state["backtests"] == 0
        assert state["notifications"] == 0
        assert state["consents"] == 0
        assert state["user_status"] == 1
        assert state["foreign"] == 1
        assert state["audit"] == 1

        rows = asyncio.run(audit_rows(url))
        assert any(row.entity_id == owner_id for row in rows)
    finally:
        asyncio.run(cleanup(url))
