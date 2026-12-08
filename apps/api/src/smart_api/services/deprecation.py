"""Admin deprecation warnings and version force-stop."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.paper import PaperEvent
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.version_deprecation import VersionDeprecation
from smart_api.notifications.service import create_notification
from smart_api.notifications.types import NotificationType
from smart_api.repositories.base import TenantContext


class DeprecationError(RuntimeError):
    """The version cannot be deprecated or force-stopped."""


async def deprecate_version(
    session: AsyncSession,
    version_id: UUID,
    *,
    message_en: str,
    message_fa: str,
    actor_id: UUID,
    now: datetime | None = None,
) -> VersionDeprecation:
    version = await session.get(StrategyVersion, version_id)
    if version is None:
        raise LookupError("version not found")
    moment = now or datetime.now(UTC)
    entry = await session.scalar(
        select(VersionDeprecation).where(VersionDeprecation.version_id == version_id)
    )
    if entry is None:
        entry = VersionDeprecation(
            version_id=version_id,
            message_en=message_en,
            message_fa=message_fa,
            deprecated_at=moment,
        )
        session.add(entry)
    else:
        entry.message_en = message_en
        entry.message_fa = message_fa
        entry.deprecated_at = moment
    await write_audit(
        session,
        actor_id=actor_id,
        action="version.deprecated",
        entity="strategy_version",
        entity_id=str(version_id),
        diff={"message_en": message_en, "message_fa": message_fa},
    )
    await session.commit()
    await session.refresh(entry)
    return entry


async def force_stop_version(
    session: AsyncSession,
    version_id: UUID,
    *,
    admin_id: UUID,
    now: datetime | None = None,
) -> int:
    moment = now or datetime.now(UTC)
    entry = await session.scalar(
        select(VersionDeprecation)
        .where(VersionDeprecation.version_id == version_id)
        .with_for_update()
    )
    if entry is None:
        raise DeprecationError("deprecate the version before forcing a stop")
    instances = (
        await session.scalars(
            select(StrategyInstance)
            .where(
                StrategyInstance.strategy_version_id == version_id,
                StrategyInstance.paper_status.in_(("running", "paused")),
            )
            .with_for_update()
        )
    ).all()
    stopped = 0
    for instance in instances:
        if instance.paper_status == "stopped":
            continue
        state = dict(instance.paper_state or {})
        state["version_force_stop"] = {"at": moment.isoformat(), "version_id": str(version_id)}
        instance.paper_state = state
        instance.paper_status = "paused"
        instance.risk_paused_at = moment
        instance.risk_pause_reason = "version_force_stopped"
        session.add(
            PaperEvent(
                user_id=instance.user_id,
                instance_id=instance.id,
                type="paused",
                payload={"version_force_stop": True, "at": moment.isoformat()},
            )
        )
        await create_notification(
            session,
            TenantContext(instance.user_id),
            notification_type=NotificationType.VERSION_FORCE_STOPPED,
            payload={"instance_id": str(instance.id), "version_force_stop": True},
            timezone_name="UTC",
            now=moment,
        )
        await write_audit(
            session,
            actor_id=admin_id,
            action="version.force_stopped",
            entity="strategy_instance",
            entity_id=str(instance.id),
            diff={"version_id": str(version_id)},
        )
        stopped += 1
    entry.force_stopped_at = moment
    entry.force_stop_reason = "admin"
    await session.commit()
    return stopped


async def version_warning(
    session: AsyncSession,
    version_id: UUID,
) -> VersionDeprecation | None:
    return await session.scalar(
        select(VersionDeprecation).where(VersionDeprecation.version_id == version_id)
    )
