"""Broker account, encrypted credential and terminal registry tables."""

from __future__ import annotations

import asyncio
import json
import os
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from smart_api.models.account import AccountCredential, BrokerAccount, Terminal
from smart_api.models.user import User
from smart_core.crypto import CredentialCipher, CredentialEnvelope
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

TELEGRAM_ID = 8301
KEY = b"\x03" * 32


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def config(url: str) -> Config:
    value = Config("alembic.ini")
    value.set_main_option("sqlalchemy.url", url)
    return value


async def delete_user(url: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE telegram_id = :telegram_id"),
                {"telegram_id": TELEGRAM_ID},
            )
    finally:
        await engine.dispose()


async def seed(url: str) -> tuple[UUID, dict[str, str], dict[str, str]]:
    cipher = CredentialCipher({"test": KEY}, "test")
    login_envelope = cipher.encrypt("12345678", aad="account:login").as_dict()
    password_envelope = cipher.encrypt("broker-password", aad="account:password").as_dict()
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = User(telegram_id=TELEGRAM_ID, username="account", language="en")
            session.add(user)
            await session.flush()
            account = BrokerAccount(
                user_id=user.id,
                server="Aron-Demo",
                login_masked="••••5678",
            )
            session.add(account)
            await session.flush()
            session.add_all(
                [
                    AccountCredential(
                        account_id=account.id,
                        kind="login",
                        envelope=login_envelope,
                    ),
                    AccountCredential(
                        account_id=account.id,
                        kind="password",
                        envelope=password_envelope,
                    ),
                    Terminal(
                        account_id=account.id,
                        prefix_path="/var/lib/smart/terminals/account",
                    ),
                ]
            )
            await session.commit()
            return account.id, login_envelope, password_envelope
    finally:
        await engine.dispose()


async def counts(url: str, account_id: UUID) -> tuple[int, int]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            credentials = await connection.scalar(
                select(func.count())
                .select_from(AccountCredential)
                .where(AccountCredential.account_id == account_id)
            )
            terminals = await connection.scalar(
                select(func.count()).select_from(Terminal).where(Terminal.account_id == account_id)
            )
            return int(credentials or 0), int(terminals or 0)
    finally:
        await engine.dispose()


def test_account_credentials_and_terminal_round_trip() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    account_id, login_envelope, password_envelope = asyncio.run(seed(url))

    async def inspect() -> tuple[str, str, int]:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                account = await session.get(BrokerAccount, account_id)
                assert account is not None
                terminal = await session.scalar(
                    select(Terminal).where(Terminal.account_id == account_id)
                )
                assert terminal is not None
                assert terminal.state == "stopped"
                return account.login_masked, account.mode, terminal.process_id or 0
        finally:
            await engine.dispose()

    try:
        login_masked, mode, process_id = asyncio.run(inspect())
        assert login_masked == "••••5678"
        assert mode == "monitor"
        assert process_id == 0

        cipher = CredentialCipher({"test": KEY}, "test")
        assert cipher.decrypt(_envelope(login_envelope), aad="account:login") == "12345678"
        assert (
            cipher.decrypt(_envelope(password_envelope), aad="account:password")
            == "broker-password"
        )

        payload = json.dumps({"login": login_envelope, "password": password_envelope})
        assert "broker-password" not in payload
        assert "12345678" not in payload
        assert asyncio.run(counts(url, account_id)) == (2, 1)
    finally:
        asyncio.run(delete_user(url))


def test_constraints_and_cascade() -> None:
    url = database_url()
    command.upgrade(config(url), "head")
    asyncio.run(delete_user(url))
    account_id, _login, _password = asyncio.run(seed(url))

    async def violations(owner_id: UUID) -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                session.add(Terminal(account_id=account_id, prefix_path="/second"))
                with pytest.raises(IntegrityError):
                    await session.commit()
            async with factory() as session:
                session.add(
                    BrokerAccount(
                        user_id=owner_id,
                        server="Aron-Demo",
                        login_masked="••••0000",
                        status="bogus",
                    )
                )
                with pytest.raises(IntegrityError):
                    await session.commit()
        finally:
            await engine.dispose()

    async def owner() -> UUID:
        engine = create_async_engine(url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as session:
                value = await session.scalar(select(User.id).where(User.telegram_id == TELEGRAM_ID))
                assert value is not None
                return value
        finally:
            await engine.dispose()

    try:
        asyncio.run(violations(asyncio.run(owner())))

        async def remove() -> None:
            engine = create_async_engine(url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                async with factory() as session:
                    account = await session.get(BrokerAccount, account_id)
                    assert account is not None
                    await session.delete(account)
                    await session.commit()
            finally:
                await engine.dispose()

        asyncio.run(remove())
        assert asyncio.run(counts(url, account_id)) == (0, 0)
    finally:
        asyncio.run(delete_user(url))


def test_migration_upgrade_and_downgrade() -> None:
    url = database_url()
    cfg = config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "d4b8e2a61f13")
    command.upgrade(cfg, "head")

    async def exists() -> bool:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                for table in ("broker_accounts", "account_credentials", "terminals"):
                    result = await connection.execute(
                        text("SELECT to_regclass(:name)"),
                        {"name": f"public.{table}"},
                    )
                    if result.scalar_one() is None:
                        return False
            return True
        finally:
            await engine.dispose()

    assert asyncio.run(exists()) is True


def _envelope(payload: dict[str, str]) -> CredentialEnvelope:
    return CredentialEnvelope.from_dict(payload)
