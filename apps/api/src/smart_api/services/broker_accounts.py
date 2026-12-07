"""Account validation, creation and per-user validation limits."""

from __future__ import annotations

import time
from typing import Protocol
from uuid import UUID

from smart_brokers.errors import (
    AuthError,
    BrokerError,
    BrokerTimeout,
    Disconnected,
)
from smart_brokers.types import BrokerAccountInfo
from smart_core.crypto import (
    CredentialCipher,
    CredentialEnvelope,
    CryptoError,
    mask_secret,
)
from smart_core.errors import AppError, ErrorCode
from smart_core.ids import uuid7
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.account import AccountCredential, BrokerAccount
from smart_api.models.user import User
from smart_api.schemas.account import (
    AccountCredentials,
    AccountResponse,
    AccountSnapshotResponse,
    AccountValidationResponse,
)


class RateLimitStore(Protocol):
    async def incr(self, key: str) -> int: ...

    async def expire(self, key: str, seconds: int) -> bool: ...

    async def ttl(self, key: str) -> int: ...


class AccountTerminator(Protocol):
    def stop(self, account_id: str) -> None: ...


class NoopAccountTerminator:
    def stop(self, account_id: str) -> None:
        return None


class AccountValidator(Protocol):
    async def validate(
        self,
        *,
        login: int,
        password: str,
        server: str,
    ) -> BrokerAccountInfo: ...


class UnavailableAccountValidator:
    async def validate(
        self,
        *,
        login: int,
        password: str,
        server: str,
    ) -> BrokerAccountInfo:
        raise Disconnected("account validation is not wired to the terminal supervisor")


def validation_error(exc: BrokerError) -> AppError:
    if isinstance(exc, AuthError):
        return AppError(
            ErrorCode.BROKER_AUTH,
            "The server rejected the login or password.",
            status_code=422,
            details={"reason": "auth"},
        )
    if isinstance(exc, BrokerTimeout):
        return AppError(
            ErrorCode.BROKER_TIMEOUT,
            "The broker did not respond in time.",
            status_code=504,
        )
    if isinstance(exc, Disconnected):
        return AppError(
            ErrorCode.BROKER_UNAVAILABLE,
            "The broker terminal is unavailable.",
            status_code=503,
        )
    return AppError(
        ErrorCode.BROKER_UNAVAILABLE,
        "The broker connection failed.",
        status_code=502,
    )


async def validate_credentials(
    validator: AccountValidator,
    payload: AccountCredentials,
) -> BrokerAccountInfo:
    try:
        return await validator.validate(
            login=payload.login,
            password=payload.password.get_secret_value(),
            server=payload.server.strip(),
        )
    except BrokerError as exc:
        raise validation_error(exc) from exc


def validation_response(
    info: BrokerAccountInfo,
    *,
    broker: str,
) -> AccountValidationResponse:
    return AccountValidationResponse(
        broker=broker,
        server=info.server,
        login_masked=mask_secret(str(info.login)),
        currency=info.currency,
        balance=info.balance,
        equity=info.equity,
        margin_used=info.margin_used,
        free_margin=info.free_margin,
        leverage=info.leverage,
        trade_allowed=info.trade_allowed,
    )


def account_response(account: BrokerAccount) -> AccountResponse:
    return AccountResponse(
        id=account.id,
        broker=account.broker,
        server=account.server,
        login_masked=account.login_masked,
        access_level=account.access_level,
        mode=account.mode,
        status=account.status,
        last_sync_at=account.last_sync_at,
        created_at=account.created_at,
    )


def snapshot_response(info: BrokerAccountInfo) -> AccountSnapshotResponse:
    return AccountSnapshotResponse(
        currency=info.currency,
        balance=info.balance,
        equity=info.equity,
        margin_used=info.margin_used,
        free_margin=info.free_margin,
        leverage=info.leverage,
        trade_allowed=info.trade_allowed,
        as_of=info.as_of,
    )


async def decrypt_credentials(
    session: AsyncSession,
    account: BrokerAccount,
    cipher: CredentialCipher,
) -> tuple[str, str]:
    rows = (
        await session.scalars(
            select(AccountCredential).where(AccountCredential.account_id == account.id)
        )
    ).all()
    envelopes = {row.kind: CredentialEnvelope.from_dict(row.envelope) for row in rows}
    if "login" not in envelopes or "password" not in envelopes:
        raise CryptoError("account credentials are incomplete")
    aad = f"account:{account.id}"
    return (
        cipher.decrypt(envelopes["login"], aad=aad),
        cipher.decrypt(envelopes["password"], aad=aad),
    )


async def create_account(
    session: AsyncSession,
    user: User,
    payload: AccountCredentials,
    *,
    validator: AccountValidator,
    cipher: CredentialCipher,
    max_accounts: int,
) -> BrokerAccount:
    count = await session.scalar(
        select(func.count()).select_from(BrokerAccount).where(BrokerAccount.user_id == user.id)
    )
    if int(count or 0) >= max_accounts:
        raise AppError(
            ErrorCode.ACCOUNT_LIMIT,
            f"Account limit reached ({max_accounts}).",
            status_code=409,
            details={"limit": max_accounts},
        )
    info = await validate_credentials(validator, payload)
    account_id = uuid7()
    aad = f"account:{account_id}"
    account = BrokerAccount(
        id=account_id,
        user_id=user.id,
        broker=payload.broker,
        server=info.server,
        login_masked=mask_secret(str(info.login)),
        access_level="investor",
        mode="monitor",
        status="connected",
        last_sync_at=info.as_of,
    )
    account.credentials = [
        AccountCredential(
            kind="login",
            envelope=cipher.encrypt(str(info.login), aad=aad).as_dict(),
        ),
        AccountCredential(
            kind="password",
            envelope=cipher.encrypt(
                payload.password.get_secret_value(),
                aad=aad,
            ).as_dict(),
        ),
    ]
    session.add(account)
    await write_audit(
        session,
        actor_id=user.id,
        action="account.created",
        entity="broker_account",
        entity_id=str(account.id),
        diff={
            "broker": account.broker,
            "server": account.server,
            "login_masked": account.login_masked,
        },
    )
    await session.commit()
    await session.refresh(account)
    return account


async def enforce_validation_limit(
    redis: RateLimitStore | None,
    *,
    user_id: UUID,
    limit: int,
    window_seconds: int,
) -> None:
    if redis is None:
        return
    bucket = int(time.time() // window_seconds)
    key = f"smart:account-validation:{user_id}:{bucket}"
    try:
        count = int(await redis.incr(key))
        if count == 1:
            await redis.expire(key, window_seconds)
        if count > limit:
            retry_after = int(await redis.ttl(key))
            raise AppError(
                ErrorCode.RATE_LIMITED,
                "Too many validation attempts.",
                status_code=429,
                details={"retry_after": max(1, retry_after)},
            )
    except AppError:
        raise
    except Exception:  # pragma: no cover - Redis outage policy
        return


async def delete_broker_account(
    session: AsyncSession,
    user: User,
    account_id: UUID,
    *,
    terminator: AccountTerminator | None = None,
) -> None:
    account = await session.scalar(
        select(BrokerAccount).where(
            BrokerAccount.id == account_id,
            BrokerAccount.user_id == user.id,
        )
    )
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND, "Account not found", status_code=404)
    if terminator is not None:
        terminator.stop(str(account.id))
    await write_audit(
        session,
        actor_id=user.id,
        action="account.deleted",
        entity="broker_account",
        entity_id=str(account.id),
        diff={
            "broker": account.broker,
            "server": account.server,
            "login_masked": account.login_masked,
        },
    )
    await session.delete(account)
    await session.commit()
