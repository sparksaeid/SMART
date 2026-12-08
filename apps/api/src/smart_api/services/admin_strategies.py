"""Admin strategy catalog, adoption, changelog and publish actions."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import Request
from smart_strategy_sdk.versioning import parse_semver
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from smart_api.audit import write_audit
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.version_deprecation import VersionDeprecation
from smart_api.schemas.admin_strategies import (
    AdminStrategyItem,
    AdminVersionItem,
    ChangelogUpdate,
)


class AdminStrategyError(RuntimeError):
    """The strategy action is not allowed in the current state."""


async def list_strategies(session: AsyncSession) -> list[AdminStrategyItem]:
    strategies = (
        await session.scalars(
            select(Strategy).options(selectinload(Strategy.versions)).order_by(Strategy.key)
        )
    ).all()
    adoption_rows = (
        await session.execute(
            select(
                StrategyInstance.strategy_version_id,
                func.count(),
            ).group_by(StrategyInstance.strategy_version_id)
        )
    ).all()
    adoption = {version_id: int(count) for version_id, count in adoption_rows}
    deprecations = {
        row.version_id: row for row in (await session.scalars(select(VersionDeprecation))).all()
    }
    items: list[AdminStrategyItem] = []
    for strategy in strategies:
        versions = sorted(
            strategy.versions,
            key=lambda item: parse_semver(item.version),
            reverse=True,
        )
        items.append(
            AdminStrategyItem(
                id=strategy.id,
                key=strategy.key,
                name=strategy.name,
                description=strategy.description,
                status=strategy.status,
                versions=[
                    AdminVersionItem(
                        id=version.id,
                        version=version.version,
                        status=version.status,
                        published_at=version.published_at,
                        changelog_en=version.changelog_en,
                        changelog_fa=version.changelog_fa,
                        adoption=adoption.get(version.id, 0),
                        deprecated_at=(
                            deprecations[version.id].deprecated_at
                            if version.id in deprecations
                            else None
                        ),
                        force_stopped_at=(
                            deprecations[version.id].force_stopped_at
                            if version.id in deprecations
                            else None
                        ),
                    )
                    for version in versions
                ],
            )
        )
    return items


async def update_changelog(
    session: AsyncSession,
    version_id: UUID,
    payload: ChangelogUpdate,
    *,
    actor_id: UUID,
    request: Request | None = None,
) -> StrategyVersion:
    version = await session.scalar(
        select(StrategyVersion)
        .options(selectinload(StrategyVersion.strategy))
        .where(StrategyVersion.id == version_id)
        .with_for_update()
    )
    if version is None:
        raise LookupError("version not found")
    if version.status == "published":
        raise AdminStrategyError("published versions are immutable")
    before = {
        "changelog_en": version.changelog_en,
        "changelog_fa": version.changelog_fa,
    }
    version.changelog_en = payload.changelog_en
    version.changelog_fa = payload.changelog_fa
    await write_audit(
        session,
        actor_id=actor_id,
        action="strategy.changelog_updated",
        entity="strategy_version",
        entity_id=str(version.id),
        diff={
            "from": before,
            "to": {
                "changelog_en": payload.changelog_en,
                "changelog_fa": payload.changelog_fa,
            },
        },
        request=request,
    )
    await session.commit()
    await session.refresh(version)
    return version


async def publish_draft(
    session: AsyncSession,
    version_id: UUID,
    *,
    actor_id: UUID,
    now: datetime | None = None,
    request: Request | None = None,
) -> tuple[StrategyVersion, bool]:
    moment = now or datetime.now(UTC)
    version = await session.scalar(
        select(StrategyVersion)
        .options(selectinload(StrategyVersion.strategy))
        .where(StrategyVersion.id == version_id)
        .with_for_update()
    )
    if version is None:
        raise LookupError("version not found")
    if version.status == "published":
        return version, False
    if version.status != "draft":
        raise AdminStrategyError("only drafts can be published")
    version.status = "published"
    version.published_at = moment
    await write_audit(
        session,
        actor_id=actor_id,
        action="strategy.publish",
        entity="strategy_version",
        entity_id=str(version.id),
        diff={"key": version.strategy.key, "version": version.version},
        request=request,
    )
    await session.commit()
    await session.refresh(version)
    return version, True
