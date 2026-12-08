"""Draft strategy instance creation and listing."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.audit import write_audit
from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.consent import Consent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.instance import (
    ChecklistItem,
    EmergencyStopRequest,
    InstanceCreate,
    InstanceEventListResponse,
    InstanceEventResponse,
    InstanceListResponse,
    InstanceResponse,
    InstanceStateResponse,
    LiveChecklistRequest,
    LiveEligibilityResponse,
    RiskDecisionListResponse,
    RiskDecisionResponse,
    UpgradeRequest,
    UpgradeResponse,
    VersionWarningResponse,
)
from smart_api.services import risk as risk_service
from smart_api.services.deprecation import version_warning
from smart_api.services.emergency import EmergencyStopError, emergency_stop
from smart_api.services.live_eligibility import CHECKLIST, CHECKLIST_VERSION, evaluate
from smart_api.services.paper import list_events, transition
from smart_api.services.strategy_params import merge_and_validate
from smart_api.services.upgrade import (
    RollbackError,
    UpgradeError,
    rollback_instance,
    upgrade_instance,
)
from smart_api.services.versioning import record_pin

router = APIRouter(prefix="/instances", tags=["instances"])
SYMBOL_RE = re.compile(r"^[A-Z0-9._-]{3,20}$")


def _symbols(values: list[str]) -> list[str]:
    cleaned = sorted({value.strip().upper() for value in values if value.strip()})
    invalid = [value for value in cleaned if not SYMBOL_RE.fullmatch(value)]
    if not cleaned or invalid:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid symbols",
            status_code=422,
            details={"symbols": invalid or ["empty"]},
        )
    return cleaned


def _response(
    instance: StrategyInstance,
    version: StrategyVersion,
    warning: Any = None,
) -> InstanceResponse:
    return InstanceResponse(
        id=instance.id,
        name=instance.name,
        strategy_key=version.strategy.key,
        version=version.version,
        params=instance.params,
        symbols=instance.symbols,
        timeframe=instance.timeframe,
        status=instance.status,
        mode=instance.mode,
        paper_status=instance.paper_status,
        virtual_balance=instance.virtual_balance,
        paper_started_at=instance.paper_started_at,
        created_at=instance.created_at,
        version_warning=(
            VersionWarningResponse(
                message_en=warning.message_en,
                message_fa=warning.message_fa,
                deprecated_at=warning.deprecated_at,
                force_stopped_at=warning.force_stopped_at,
            )
            if warning is not None
            else None
        ),
    )


def _state(instance: StrategyInstance) -> InstanceStateResponse:
    emergency = (instance.paper_state or {}).get("emergency_stop") or {}
    return InstanceStateResponse(
        id=instance.id,
        name=instance.name,
        status=instance.status,
        mode=instance.mode,
        paper_status=instance.paper_status,
        virtual_balance=instance.virtual_balance,
        paper_started_at=instance.paper_started_at,
        flatten_requested=bool(emergency.get("flatten_requested")),
    )


def _version_statement(key: str, version: str) -> Select[Any]:
    return (
        select(StrategyVersion)
        .join(Strategy)
        .options(selectinload(StrategyVersion.strategy))
        .where(
            Strategy.key == key,
            Strategy.status == "active",
            StrategyVersion.version == version,
            StrategyVersion.status == "published",
        )
    )


@router.post("", response_model=InstanceResponse, status_code=201)
async def create_instance(
    payload: InstanceCreate,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceResponse:
    version = await session.scalar(_version_statement(payload.strategy_key, payload.version))
    if version is None:
        raise AppError(ErrorCode.NOT_FOUND, "Published version not found", status_code=404)
    params = merge_and_validate(version.params_schema, payload.params)
    name = (payload.name or "").strip() or f"{version.strategy.name} {version.version}"
    instance = StrategyInstance(
        user_id=user.id,
        strategy_version_id=version.id,
        name=name,
        params=params,
        symbols=_symbols(payload.symbols),
        timeframe=payload.timeframe.upper(),
        status="draft",
    )
    session.add(instance)
    await session.flush()
    await record_pin(
        session,
        user_id=user.id,
        instance=instance,
        to_version=version,
        action="created",
    )
    await write_audit(
        session,
        actor_id=user.id,
        action="instance.created",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"strategy": version.strategy.key, "version": version.version},
        request=request,
    )
    await session.commit()
    await session.refresh(instance)
    return _response(instance, version)


@router.get("", response_model=InstanceListResponse)
async def list_instances(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceListResponse:
    statement = (
        select(StrategyInstance)
        .options(
            selectinload(StrategyInstance.strategy_version).selectinload(StrategyVersion.strategy)
        )
        .where(StrategyInstance.user_id == user.id)
        .order_by(StrategyInstance.created_at.desc())
    )
    rows = (await session.scalars(statement)).all()
    return InstanceListResponse(
        items=[_response(instance, instance.strategy_version) for instance in rows]
    )


@router.get("/{instance_id}", response_model=InstanceResponse)
async def get_instance(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceResponse:
    statement = (
        select(StrategyInstance)
        .options(
            selectinload(StrategyInstance.strategy_version).selectinload(StrategyVersion.strategy)
        )
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    instance = cast(StrategyInstance | None, await session.scalar(statement))
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    warning = await version_warning(session, instance.strategy_version_id)
    return _response(instance, instance.strategy_version, warning)


@router.post("/{instance_id}/start", response_model=InstanceStateResponse)
async def start_instance(
    instance_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceStateResponse:
    return _state(await transition(session, user, instance_id, "start", request))


@router.post("/{instance_id}/pause", response_model=InstanceStateResponse)
async def pause_instance(
    instance_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceStateResponse:
    return _state(await transition(session, user, instance_id, "pause", request))


@router.post("/{instance_id}/stop", response_model=InstanceStateResponse)
async def stop_instance(
    instance_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceStateResponse:
    return _state(await transition(session, user, instance_id, "stop", request))


@router.get("/{instance_id}/events", response_model=InstanceEventListResponse)
async def instance_events(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    language: Literal["fa", "en"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> InstanceEventListResponse:
    selected: Literal["fa", "en"] = language or cast(
        Literal["fa", "en"], user.language if user.language in {"fa", "en"} else "en"
    )
    rows = await list_events(
        session,
        user,
        instance_id,
        language=selected,
        limit=limit,
    )
    return InstanceEventListResponse(
        items=[
            InstanceEventResponse(
                id=event.id,
                type=event.type,
                message=message,
                payload=event.payload,
                created_at=event.created_at,
            )
            for event, message in rows
        ]
    )


def _live_response(
    instance: StrategyInstance,
    *,
    risk_accepted: bool,
    min_days: int,
) -> LiveEligibilityResponse:
    result = evaluate(
        instance,
        risk_disclosure_accepted=risk_accepted,
        min_paper_days=min_days,
    )
    return LiveEligibilityResponse(
        eligible=result.eligible,
        paper_days=result.paper_days,
        remaining_days=result.remaining_days,
        missing_items=list(result.missing_items),
        checklist_version=result.checklist_version,
        checklist_accepted=result.checklist_accepted,
        risk_disclosure_accepted=result.risk_disclosure_accepted,
        checklist=[ChecklistItem(**item) for item in CHECKLIST],
    )


async def _risk_accepted(session: AsyncSession, user_id: UUID) -> bool:
    found = await session.scalar(
        select(Consent.id)
        .where(
            Consent.user_id == user_id,
            Consent.kind == "risk_disclosure",
        )
        .limit(1)
    )
    return found is not None


@router.get("/{instance_id}/live-eligibility", response_model=LiveEligibilityResponse)
async def live_eligibility(
    instance_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LiveEligibilityResponse:
    instance = await session.scalar(
        select(StrategyInstance).where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    settings = request.app.state.settings
    return _live_response(
        instance,
        risk_accepted=await _risk_accepted(session, user.id),
        min_days=int(settings.min_paper_days),
    )


@router.post("/{instance_id}/live-checklist", response_model=LiveEligibilityResponse)
async def accept_live_checklist(
    instance_id: UUID,
    payload: LiveChecklistRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LiveEligibilityResponse:
    instance = await session.scalar(
        select(StrategyInstance)
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
        .with_for_update()
    )
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    if instance.mode != "paper":
        raise AppError(ErrorCode.CONFLICT, "Instance is not in paper mode", status_code=409)
    if not payload.accepted:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "The live checklist must be acknowledged",
            status_code=422,
        )
    current = instance.live_checklist_version
    if payload.version != CHECKLIST_VERSION:
        raise AppError(
            ErrorCode.CONFLICT,
            "Live checklist version is outdated",
            status_code=409,
            details={"expected": CHECKLIST_VERSION, "received": payload.version},
        )
    settings = request.app.state.settings
    if current != CHECKLIST_VERSION:
        instance.live_checklist_version = CHECKLIST_VERSION
        instance.live_checklist_accepted_at = datetime.now(UTC)
        await write_audit(
            session,
            actor_id=user.id,
            action="paper.live_checklist",
            entity="strategy_instance",
            entity_id=str(instance.id),
            diff={"version": CHECKLIST_VERSION},
            request=request,
        )
        await session.commit()
        await session.refresh(instance)
    return _live_response(
        instance,
        risk_accepted=await _risk_accepted(session, user.id),
        min_days=int(settings.min_paper_days),
    )


@router.get("/{instance_id}/risk-decisions", response_model=RiskDecisionListResponse)
async def risk_decisions(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    language: Literal["fa", "en"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> RiskDecisionListResponse:
    exists = await session.scalar(
        select(StrategyInstance.id).where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if exists is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    selected: Literal["fa", "en"] = language or cast(
        Literal["fa", "en"], user.language if user.language in {"fa", "en"} else "en"
    )
    rows = await risk_service.list_decisions(
        session,
        user,
        instance_id,
        language=selected,
        limit=limit,
    )
    return RiskDecisionListResponse(
        items=[
            RiskDecisionResponse(
                id=record.id,
                action=record.action,
                reason=record.reason,
                message=message,
                quantity=record.quantity,
                risk_pct=record.risk_pct,
                risk_amount=record.risk_amount,
                payload=record.payload,
                created_at=record.created_at,
            )
            for record, message in rows
        ]
    )


@router.post("/{instance_id}/resume", response_model=InstanceStateResponse)
async def resume_instance(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceStateResponse:
    try:
        instance = await risk_service.resume(session, user, instance_id)
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except risk_service.RiskResumeError as exc:
        raise AppError(ErrorCode.CONFLICT, "Instance is not risk-paused", status_code=409) from exc
    return _state(instance)


@router.post("/{instance_id}/emergency-stop", response_model=InstanceStateResponse)
async def emergency_instance(
    instance_id: UUID,
    payload: EmergencyStopRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InstanceStateResponse:
    try:
        instance = await emergency_stop(
            session,
            user,
            instance_id,
            mode=payload.mode,
            hold_ms=payload.hold_ms,
            confirmed=payload.confirmed,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except EmergencyStopError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    return _state(instance)


@router.post("/{instance_id}/upgrade", response_model=UpgradeResponse)
async def upgrade_instance_version(
    instance_id: UUID,
    payload: UpgradeRequest,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UpgradeResponse:
    try:
        instance = await upgrade_instance(
            session,
            user,
            instance_id,
            payload.version_id,
            resume_paper=payload.resume_paper,
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except UpgradeError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    version = await session.get(StrategyVersion, payload.version_id)
    if version is None:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404)
    return UpgradeResponse(
        instance_id=instance.id,
        version=version.version,
        params=instance.params,
        paper_status=instance.paper_status,
    )


@router.post("/{instance_id}/rollback", response_model=UpgradeResponse)
async def rollback_instance_version(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UpgradeResponse:
    try:
        instance = await rollback_instance(session, user, instance_id)
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except RollbackError as exc:
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=409) from exc
    version = await session.get(StrategyVersion, instance.strategy_version_id)
    if version is None:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404)
    return UpgradeResponse(
        instance_id=instance.id,
        version=version.version,
        params=instance.params,
        paper_status=instance.paper_status,
    )
