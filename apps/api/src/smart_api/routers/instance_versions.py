"""Instance version update, history, compare, upgrade and rollback routes."""

from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.auth.dependencies import get_current_user
from smart_api.deps import get_session
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.schemas.instance import UpgradeRequest, UpgradeResponse
from smart_api.schemas.versioning import (
    CompareVersionsRequest,
    CompareVersionsResponse,
    ParamChangeResponse,
    UpdateCardResponse,
    VersionHistoryItem,
    VersionHistoryResponse,
)
from smart_api.services.backtest_queue import BacktestQueue
from smart_api.services.upgrade import (
    RollbackError,
    UpgradeError,
    rollback_instance,
    upgrade_instance,
)
from smart_api.services.version_compare import CompareVersionError, compare_versions
from smart_api.services.version_diff import build_update, latest_compatible

router = APIRouter(prefix="/instances", tags=["instance-versions"])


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


@router.get("/{instance_id}/update", response_model=UpdateCardResponse)
async def instance_update(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UpdateCardResponse:
    instance = await session.scalar(
        select(StrategyInstance)
        .options(selectinload(StrategyInstance.strategy_version))
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if instance is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    current = instance.strategy_version
    versions = (
        await session.scalars(
            select(StrategyVersion).where(
                StrategyVersion.strategy_id == current.strategy_id,
                StrategyVersion.status == "published",
            )
        )
    ).all()
    candidate = latest_compatible(versions, current=current.version, engine_version="1.0.0")
    if candidate is None:
        return UpdateCardResponse(
            available=False,
            breaking=False,
            current_version=current.version,
            latest_version=None,
            latest_version_id=None,
            changelog_en="",
            changelog_fa="",
            changes=[],
            reason="up to date",
        )
    card = build_update(current, candidate, engine_version="1.0.0")
    return UpdateCardResponse(
        available=card.available,
        breaking=card.breaking,
        current_version=card.current_version,
        latest_version=card.latest_version,
        latest_version_id=card.latest_version_id,
        changelog_en=card.changelog_en,
        changelog_fa=card.changelog_fa,
        changes=[
            ParamChangeResponse(
                key=change.key,
                kind=change.kind,
                old_key=change.old_key,
                old=change.old,
                new=change.new,
            )
            for change in card.changes
        ],
        reason=card.reason,
    )


@router.get("/{instance_id}/version-history", response_model=VersionHistoryResponse)
async def instance_version_history(
    instance_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> VersionHistoryResponse:
    exists = await session.scalar(
        select(StrategyInstance.id).where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
    )
    if exists is None:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404)
    rows = (
        await session.scalars(
            select(InstanceVersionHistory)
            .where(InstanceVersionHistory.instance_id == instance_id)
            .order_by(InstanceVersionHistory.created_at)
        )
    ).all()
    items: list[VersionHistoryItem] = []
    for row in rows:
        to_version = await session.get(StrategyVersion, row.to_version_id)
        from_version = (
            await session.get(StrategyVersion, row.from_version_id) if row.from_version_id else None
        )
        if to_version is None:
            continue
        items.append(
            VersionHistoryItem(
                action=row.action,
                from_version=from_version.version if from_version else None,
                to_version=to_version.version,
                from_params=row.from_params,
                to_params=row.to_params,
                created_at=row.created_at,
            )
        )
    return VersionHistoryResponse(items=items)


@router.post(
    "/{instance_id}/compare-versions",
    response_model=CompareVersionsResponse,
    status_code=202,
)
async def compare_instance_versions(
    instance_id: UUID,
    payload: CompareVersionsRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompareVersionsResponse:
    try:
        outcome = await compare_versions(
            session,
            user,
            instance_id,
            payload,
            settings=request.app.state.settings,
            queue=cast(BacktestQueue, request.app.state.backtest_queue),
        )
    except LookupError as exc:
        raise AppError(ErrorCode.NOT_FOUND, "Instance not found", status_code=404) from exc
    except CompareVersionError as exc:
        reason = str(exc)
        raise AppError(
            ErrorCode.CONFLICT,
            reason,
            status_code=409,
            details={"reason": reason},
        ) from exc
    return CompareVersionsResponse(
        current_run_id=outcome.current.run.id,
        candidate_run_id=outcome.candidate.run.id,
        current_cached=outcome.current.cached,
        candidate_cached=outcome.candidate.cached,
    )
