"""Published strategy catalog, detail and version endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from smart_core.errors import AppError, ErrorCode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.auth.dependencies import get_current_user
from smart_api.content.risk_disclosure import get_disclosure
from smart_api.deps import get_session
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.user import User
from smart_api.schemas.strategy import (
    CatalogItem,
    CatalogResponse,
    Changelog,
    StrategyDetail,
    VersionDetail,
    VersionSummary,
)

router = APIRouter(prefix="/strategies", tags=["strategies"])
Language = Literal["fa", "en"]


def _published_at(version: StrategyVersion) -> datetime:
    assert version.published_at is not None
    return version.published_at


def _summary(version: StrategyVersion) -> VersionSummary:
    return VersionSummary(
        version=version.version,
        min_engine_version=version.min_engine_version,
        published_at=_published_at(version),
    )


def _detail(
    strategy: Strategy,
    version: StrategyVersion,
    language: Language,
) -> VersionDetail:
    return VersionDetail(
        key=strategy.key,
        name=strategy.name,
        version=version.version,
        changelog=Changelog(en=version.changelog_en, fa=version.changelog_fa),
        params_schema=version.params_schema,
        defaults=version.defaults,
        min_engine_version=version.min_engine_version,
        content_hash=version.content_hash,
        published_at=_published_at(version),
        disclaimer=get_disclosure(language).text,
    )


def _catalog_item(version: StrategyVersion) -> CatalogItem:
    return CatalogItem(
        key=version.strategy.key,
        name=version.strategy.name,
        description=version.strategy.description,
        version=version.version,
        min_engine_version=version.min_engine_version,
        published_at=_published_at(version),
    )


@router.get("", response_model=CatalogResponse)
async def get_catalog(
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CatalogResponse:
    statement = (
        select(StrategyVersion)
        .join(Strategy)
        .options(selectinload(StrategyVersion.strategy))
        .where(StrategyVersion.status == "published", Strategy.status == "active")
        .order_by(StrategyVersion.published_at.desc(), StrategyVersion.version.desc())
    )
    rows = (await session.scalars(statement)).all()
    latest: dict[str, StrategyVersion] = {}
    for version in rows:
        latest.setdefault(version.strategy.key, version)
    return CatalogResponse(items=[_catalog_item(version) for version in latest.values()])


@router.get("/{key}", response_model=StrategyDetail)
async def get_strategy(
    key: str,
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    language: Language = "en",
) -> StrategyDetail:
    strategy = await session.scalar(
        select(Strategy).where(Strategy.key == key, Strategy.status == "active")
    )
    if strategy is None:
        raise AppError(ErrorCode.NOT_FOUND, "Strategy not found", status_code=404)
    statement = (
        select(StrategyVersion)
        .where(
            StrategyVersion.strategy_id == strategy.id,
            StrategyVersion.status == "published",
        )
        .order_by(StrategyVersion.published_at.desc(), StrategyVersion.version.desc())
    )
    versions = (await session.scalars(statement)).all()
    if not versions:
        raise AppError(ErrorCode.NOT_FOUND, "No published version", status_code=404)
    return StrategyDetail(
        key=strategy.key,
        name=strategy.name,
        description=strategy.description,
        versions=[_summary(version) for version in versions],
        latest=_detail(strategy, versions[0], language),
    )


@router.get("/{key}/versions/{version}", response_model=VersionDetail)
async def get_version(
    key: str,
    version: str,
    _user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    language: Language = "en",
) -> VersionDetail:
    statement = (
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
    row = await session.scalar(statement)
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND, "Version not found", status_code=404)
    return _detail(row.strategy, row, language)
