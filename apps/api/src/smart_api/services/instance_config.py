"""Read and update the persisted risk, session and news config for an instance."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import Request
from smart_core.errors import AppError, ErrorCode
from smart_engine.sessions import SessionConfig, session_preset
from smart_news.gate import NewsSettings
from smart_risk.profile import RiskCaps, RiskProfile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.instance_config import InstanceConfigResponse, InstanceConfigUpdate
from smart_api.services.platform_flags import caps_from_flags, read_flags


def default_risk() -> RiskProfile:
    return RiskProfile()


def default_session() -> SessionConfig:
    return session_preset("london")


def default_news() -> NewsSettings:
    return NewsSettings()


def risk_for(instance: StrategyInstance) -> RiskProfile:
    return RiskProfile.from_dict(instance.risk_profile) if instance.risk_profile else default_risk()


def session_for(instance: StrategyInstance) -> SessionConfig:
    return (
        SessionConfig.from_dict(instance.session_config)
        if instance.session_config
        else default_session()
    )


def news_for(instance: StrategyInstance) -> NewsSettings:
    return NewsSettings.from_dict(instance.news_config) if instance.news_config else default_news()


async def get_config(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
) -> InstanceConfigResponse:
    instance = await _owned(session, user, instance_id)
    flags = await read_flags(session)
    caps = caps_from_flags(flags)
    risk = risk_for(instance).clamped(caps)
    return InstanceConfigResponse(
        risk_profile=risk.profile.to_dict(),
        session_config=session_for(instance).to_dict(),
        news_config=news_for(instance).to_dict(),
        caps=caps.to_dict(),
        clamped=[
            {
                "field": item.field,
                "requested": str(item.requested),
                "effective": str(item.effective),
            }
            for item in risk.clamped
        ],
    )


async def update_config(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    payload: InstanceConfigUpdate,
    request: Request | None = None,
) -> InstanceConfigResponse:
    instance = await _owned(session, user, instance_id, lock=True)
    flags = await read_flags(session)
    caps = caps_from_flags(flags)
    before = _snapshot(instance)
    clamped: list[dict[str, Any]] = []

    if payload.risk_profile is not None:
        try:
            requested = dict(payload.risk_profile)
            prepared = _prepare_risk(requested, caps)
            result = RiskProfile.from_dict(prepared).clamped(caps)
        except (TypeError, ValueError) as exc:
            raise _invalid("risk_profile", str(exc)) from exc
        instance.risk_profile = result.profile.to_dict()
        clamped = _clamped_fields(requested, result.profile)

    if payload.session_config is not None:
        try:
            instance.session_config = SessionConfig.from_dict(payload.session_config).to_dict()
        except (KeyError, TypeError, ValueError) as exc:
            raise _invalid("session_config", str(exc)) from exc

    if payload.news_config is not None:
        try:
            instance.news_config = NewsSettings.from_dict(payload.news_config).to_dict()
        except (TypeError, ValueError) as exc:
            raise _invalid("news_config", str(exc)) from exc

    after = _snapshot(instance)
    if before != after:
        await write_audit(
            session,
            actor_id=user.id,
            action="instance.config_updated",
            entity="strategy_instance",
            entity_id=str(instance.id),
            diff={"from": before, "to": after, "clamped": clamped},
            request=request,
        )
    await session.commit()
    await session.refresh(instance)
    response = await get_config(session, user, instance_id)
    response.clamped = clamped
    return response


async def _owned(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    *,
    lock: bool = False,
) -> StrategyInstance:
    query = select(StrategyInstance).where(
        StrategyInstance.id == instance_id,
        StrategyInstance.user_id == user.id,
    )
    if lock:
        query = query.with_for_update()
    instance = await session.scalar(query)
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    return instance


def _snapshot(instance: StrategyInstance) -> dict[str, Any]:
    return {
        "risk_profile": instance.risk_profile,
        "session_config": instance.session_config,
        "news_config": instance.news_config,
    }


def _invalid(field: str, message: str) -> AppError:
    return AppError(
        ErrorCode.VALIDATION_ERROR,
        f"Invalid {field}: {message}",
        status_code=422,
        details={"field": field},
    )


def _prepare_risk(data: dict[str, Any], caps: RiskCaps) -> dict[str, Any]:
    prepared = dict(data)
    risk = _decimal(prepared.get("max_risk_per_trade_pct"), "1")
    total = _decimal(prepared.get("max_total_open_risk_pct"), "5")
    prepared["max_risk_per_trade_pct"] = str(min(risk, caps.max_risk_per_trade_pct))
    prepared["max_total_open_risk_pct"] = str(
        max(
            _decimal(prepared["max_risk_per_trade_pct"], "1"),
            min(total, caps.max_total_open_risk_pct),
        )
    )
    daily = _decimal(prepared.get("daily_loss_limit_pct"), "5")
    weekly = _decimal(prepared.get("weekly_loss_limit_pct"), "10")
    prepared["daily_loss_limit_pct"] = str(min(daily, caps.max_daily_loss_limit_pct))
    prepared["weekly_loss_limit_pct"] = str(
        max(
            _decimal(prepared["daily_loss_limit_pct"], "5"),
            min(weekly, caps.max_weekly_loss_limit_pct),
        )
    )
    if "max_drawdown_pct" in prepared:
        prepared["max_drawdown_pct"] = str(
            min(_decimal(prepared["max_drawdown_pct"], "20"), caps.max_drawdown_pct)
        )
    return prepared


def _clamped_fields(requested: dict[str, Any], effective: Any) -> list[dict[str, Any]]:
    fields = (
        "sizing_value",
        "max_risk_per_trade_pct",
        "max_total_open_risk_pct",
        "max_lots",
        "daily_loss_limit_pct",
        "weekly_loss_limit_pct",
        "max_drawdown_pct",
        "max_spread_pips",
        "max_slippage_pips",
        "min_free_margin_pct",
        "margin_level_floor_pct",
        "min_stop_loss_pips",
        "max_stop_loss_pips",
    )
    changes: list[dict[str, Any]] = []
    for field in fields:
        if field not in requested:
            continue
        try:
            before = _decimal(requested[field], str(getattr(effective, field)))
        except (TypeError, ValueError):
            continue
        after = _decimal(getattr(effective, field), "0")
        if before != after:
            changes.append({"field": field, "requested": str(before), "effective": str(after)})
    return changes


def _decimal(value: Any, default: str) -> Decimal:
    return Decimal(str(value if value is not None else default))
