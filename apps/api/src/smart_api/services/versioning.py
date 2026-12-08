"""Pinned strategy versions and append-only instance history."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.strategy import StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance

HistoryAction = Literal["created", "upgrade", "rollback"]


class PinError(RuntimeError):
    """The instance pin does not resolve to a published version."""


async def pinned_version(
    session: AsyncSession,
    instance: StrategyInstance,
) -> StrategyVersion:
    version = await session.scalar(
        select(StrategyVersion).where(
            StrategyVersion.id == instance.strategy_version_id,
            StrategyVersion.status == "published",
        )
    )
    if version is None:
        raise PinError("instance version pin is missing or not published")
    return version


async def record_pin(
    session: AsyncSession,
    *,
    user_id: UUID,
    instance: StrategyInstance,
    to_version: StrategyVersion,
    action: HistoryAction,
    from_version: StrategyVersion | None = None,
    actor_id: UUID | None = None,
    from_params: dict[str, Any] | None = None,
    to_params: dict[str, Any] | None = None,
) -> InstanceVersionHistory:
    entry = InstanceVersionHistory(
        user_id=user_id,
        instance_id=instance.id,
        from_version_id=from_version.id if from_version else None,
        to_version_id=to_version.id,
        from_params=(
            dict(from_params)
            if from_params is not None
            else dict(instance.params)
            if from_version
            else {}
        ),
        to_params=dict(to_params) if to_params is not None else dict(instance.params),
        action=action,
        actor_id=actor_id or user_id,
    )
    session.add(entry)
    await session.flush()
    return entry
