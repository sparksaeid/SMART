"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from smart_api.services.broker_accounts import AccountTerminator, AccountValidator


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with factory() as session:
        yield session


def get_account_validator(request: Request) -> AccountValidator:
    return cast(AccountValidator, request.app.state.account_validator)


def get_account_terminator(request: Request) -> AccountTerminator:
    return cast(AccountTerminator, request.app.state.account_terminator)
