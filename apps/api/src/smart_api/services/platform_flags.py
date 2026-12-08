"""Platform flags, risk ceilings and quota overrides."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import Request
from smart_risk.profile import RiskCaps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.platform_flags import PlatformFlags
from smart_api.schemas.admin_flags import FlagsUpdate, PlatformFlagsResponse
from smart_api.services.backtest_limits import LimitPolicy


def effective_flags(stored: PlatformFlags | None) -> PlatformFlags:
    if stored is not None:
        return stored
    return PlatformFlags(
        id=1,
        live_trading_enabled=False,
        risk_max_risk_percent=Decimal("2"),
        risk_max_total_open_percent=Decimal("10"),
        risk_max_daily_loss_percent=Decimal("10"),
        backtest_max_concurrent=2,
        backtest_max_years=5,
        backtest_daily_quota=30,
    )


async def read_flags(session: AsyncSession) -> PlatformFlags:
    return effective_flags(await session.get(PlatformFlags, 1))


async def update_flags(
    session: AsyncSession,
    *,
    admin_id: UUID,
    payload: FlagsUpdate,
    request: Request | None = None,
) -> PlatformFlags:
    stored = await session.scalar(
        select(PlatformFlags).where(PlatformFlags.id == 1).with_for_update()
    )
    current = effective_flags(stored)
    before = _flags_dict(current)
    values: dict[str, Any] = payload.model_dump(exclude_none=True)
    if stored is None:
        stored = PlatformFlags(id=1, **values, updated_by=admin_id)
        session.add(stored)
    else:
        for key, value in values.items():
            setattr(stored, key, value)
        stored.updated_by = admin_id
    after = _flags_dict(stored)
    await write_audit(
        session,
        actor_id=admin_id,
        action="admin.flags_updated",
        entity="platform",
        entity_id="flags",
        diff={"from": before, "to": after},
        request=request,
    )
    await session.commit()
    await session.refresh(stored)
    return stored


def flags_response(flags: PlatformFlags) -> PlatformFlagsResponse:
    return PlatformFlagsResponse(
        live_trading_enabled=flags.live_trading_enabled,
        risk_max_risk_percent=Decimal(flags.risk_max_risk_percent),
        risk_max_total_open_percent=Decimal(flags.risk_max_total_open_percent),
        risk_max_daily_loss_percent=Decimal(flags.risk_max_daily_loss_percent),
        backtest_max_concurrent=flags.backtest_max_concurrent,
        backtest_max_years=flags.backtest_max_years,
        backtest_daily_quota=flags.backtest_daily_quota,
        updated_at=getattr(flags, "updated_at", None),
        updated_by=flags.updated_by,
    )


def caps_from_flags(flags: PlatformFlags) -> RiskCaps:
    return RiskCaps(
        max_risk_per_trade_pct=Decimal(flags.risk_max_risk_percent),
        max_total_open_risk_pct=Decimal(flags.risk_max_total_open_percent),
        max_daily_loss_limit_pct=Decimal(flags.risk_max_daily_loss_percent),
    )


def limits_from_flags(flags: PlatformFlags) -> LimitPolicy:
    return LimitPolicy(
        max_concurrent=flags.backtest_max_concurrent,
        max_years=flags.backtest_max_years,
        daily_quota=flags.backtest_daily_quota,
        overflow="reject",
    )


def _flags_dict(flags: PlatformFlags) -> dict[str, Any]:
    return {
        "live_trading_enabled": flags.live_trading_enabled,
        "risk_max_risk_percent": str(flags.risk_max_risk_percent),
        "risk_max_total_open_percent": str(flags.risk_max_total_open_percent),
        "risk_max_daily_loss_percent": str(flags.risk_max_daily_loss_percent),
        "backtest_max_concurrent": flags.backtest_max_concurrent,
        "backtest_max_years": flags.backtest_max_years,
        "backtest_daily_quota": flags.backtest_daily_quota,
    }
