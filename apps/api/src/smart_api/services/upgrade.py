"""Atomic strategy-version upgrade with parameter migration."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from smart_strategy_sdk.versioning import VersioningError, is_compatible_update
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.version_deprecation import VersionDeprecation
from smart_api.services.strategy_params import merge_and_validate
from smart_api.services.versioning import record_pin


class UpgradeError(RuntimeError):
    """The instance cannot be upgraded to the requested version."""


class RollbackError(RuntimeError):
    """The instance cannot be rolled back to its previous pin."""


def migrate_params(
    old_params: dict[str, Any],
    new_schema: dict[str, Any],
    new_defaults: dict[str, Any],
) -> dict[str, Any]:
    properties = new_schema.get("properties") or {}
    values: dict[str, Any] = {}
    for key, raw in properties.items():
        prop = raw if isinstance(raw, dict) else {}
        old_key = str(prop.get("x-renamed-from", key))
        if old_key in old_params:
            values[key] = old_params[old_key]
        elif key in new_defaults:
            values[key] = new_defaults[key]
    return merge_and_validate(new_schema, values)


async def upgrade_instance(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
    candidate_version_id: UUID,
    *,
    engine_version: str = "1.0.0",
    resume_paper: bool = False,
    now: datetime | None = None,
) -> StrategyInstance:
    moment = now or datetime.now(UTC)
    instance = await session.scalar(
        select(StrategyInstance)
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
        .with_for_update()
    )
    if instance is None:
        raise LookupError("instance not found")
    current = await session.get(StrategyVersion, instance.strategy_version_id)
    candidate = await session.get(StrategyVersion, candidate_version_id)
    if current is None or candidate is None:
        raise UpgradeError("version not found")
    if candidate.status != "published" or candidate.strategy_id != current.strategy_id:
        raise UpgradeError("candidate must be a published version of the same strategy")
    force_stopped = await session.scalar(
        select(VersionDeprecation.id).where(
            VersionDeprecation.version_id == candidate.id,
            VersionDeprecation.force_stopped_at.is_not(None),
        )
    )
    if force_stopped is not None:
        raise UpgradeError("candidate version was force-stopped")
    try:
        compatible = is_compatible_update(
            current.version,
            candidate.version,
            engine_version=engine_version,
            min_engine_version=candidate.min_engine_version,
        )
    except VersioningError as exc:
        raise UpgradeError(str(exc)) from exc
    if not compatible.compatible:
        raise UpgradeError(compatible.reason)
    try:
        migrated = migrate_params(
            dict(instance.params),
            candidate.params_schema,
            candidate.defaults,
        )
    except Exception as exc:
        raise UpgradeError("parameter migration failed") from exc

    old_params = dict(instance.params)
    instance.strategy_version_id = candidate.id
    instance.params = migrated
    if resume_paper and instance.paper_status == "paused":
        instance.paper_status = "running"
        instance.paper_run_since = moment
    await record_pin(
        session,
        user_id=user.id,
        instance=instance,
        to_version=candidate,
        action="upgrade",
        from_version=current,
        actor_id=user.id,
        from_params=old_params,
        to_params=migrated,
    )
    await write_audit(
        session,
        actor_id=user.id,
        action="instance.upgrade",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"from": current.version, "to": candidate.version},
    )
    await session.commit()
    await session.refresh(instance)
    return instance


async def rollback_instance(
    session: AsyncSession,
    user: User,
    instance_id: UUID,
) -> StrategyInstance:
    instance = await session.scalar(
        select(StrategyInstance)
        .where(
            StrategyInstance.id == instance_id,
            StrategyInstance.user_id == user.id,
        )
        .with_for_update()
    )
    if instance is None:
        raise LookupError("instance not found")
    last_upgrade = await session.scalar(
        select(InstanceVersionHistory)
        .where(
            InstanceVersionHistory.instance_id == instance.id,
            InstanceVersionHistory.action == "upgrade",
            InstanceVersionHistory.from_version_id.is_not(None),
        )
        .order_by(InstanceVersionHistory.created_at.desc())
        .limit(1)
    )
    if last_upgrade is None or last_upgrade.from_version_id is None:
        raise RollbackError("no previous version is recorded")
    if instance.strategy_version_id == last_upgrade.from_version_id:
        raise RollbackError("instance is already on the previous version")
    previous = await session.get(StrategyVersion, last_upgrade.from_version_id)
    current = await session.get(StrategyVersion, instance.strategy_version_id)
    if previous is None or previous.status != "published" or current is None:
        raise RollbackError("previous version is no longer published")
    current_params = dict(instance.params)
    instance.strategy_version_id = previous.id
    instance.params = dict(last_upgrade.from_params)
    await record_pin(
        session,
        user_id=user.id,
        instance=instance,
        to_version=previous,
        action="rollback",
        from_version=current,
        actor_id=user.id,
        from_params=current_params,
        to_params=dict(last_upgrade.from_params),
    )
    await write_audit(
        session,
        actor_id=user.id,
        action="instance.rollback",
        entity="strategy_instance",
        entity_id=str(instance.id),
        diff={"from": current.version, "to": previous.version},
    )
    await session.commit()
    await session.refresh(instance)
    return instance
