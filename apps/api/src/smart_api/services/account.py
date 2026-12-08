"""Tenant-scoped account export and deletion."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.account import BrokerAccount
from smart_api.models.backtest import BacktestRun
from smart_api.models.consent import Consent
from smart_api.models.notification import Notification
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.user_limit import UserLimit
from smart_api.models.user_settings import UserSettings
from smart_api.notifications.policy import effective_types
from smart_api.notifications.service import preferences_from_settings
from smart_api.repositories.base import TenantContext
from smart_api.repositories.settings import UserSettingsRepository
from smart_api.services.broker_accounts import AccountTerminator


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


async def export_data(session: AsyncSession, user: User) -> dict[str, Any]:
    tenant = TenantContext(user_id=user.id)
    consents = await session.scalars(
        select(Consent).where(Consent.user_id == user.id).order_by(Consent.accepted_at)
    )
    notifications = await session.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at)
    )
    settings = await UserSettingsRepository(session, tenant).get_or_create()
    accounts = (
        await session.scalars(
            select(BrokerAccount)
            .where(BrokerAccount.user_id == user.id)
            .order_by(BrokerAccount.created_at)
        )
    ).all()
    instance_rows = (
        await session.execute(
            select(StrategyInstance, StrategyVersion, Strategy)
            .join(
                StrategyVersion,
                StrategyVersion.id == StrategyInstance.strategy_version_id,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .where(StrategyInstance.user_id == user.id)
            .order_by(StrategyInstance.created_at)
        )
    ).all()
    backtests = (
        await session.scalars(
            select(BacktestRun)
            .where(BacktestRun.user_id == user.id)
            .order_by(BacktestRun.created_at)
        )
    ).all()
    limits = await session.scalar(select(UserLimit).where(UserLimit.user_id == user.id))

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": str(user.id),
            "telegram_id": user.telegram_id,
            "username": user.username,
            "language": user.language,
            "timezone": user.timezone,
            "theme": user.theme,
            "plan": user.plan,
            "created_at": _iso(user.created_at),
        },
        "consents": [
            {
                "id": str(consent.id),
                "kind": consent.kind,
                "version": consent.version,
                "language": consent.language,
                "text_hash": consent.text_hash,
                "accepted_at": _iso(consent.accepted_at),
            }
            for consent in consents
        ],
        "notifications": [
            {
                "id": str(notification.id),
                "type": notification.type,
                "payload": notification.payload,
                "created_at": _iso(notification.created_at),
                "deliver_after": _iso(notification.deliver_after),
                "read_at": _iso(notification.read_at),
            }
            for notification in notifications
        ],
        "settings": {
            "haptics_enabled": settings.haptics_enabled,
            "number_format": settings.number_format,
            "notification_types": effective_types(preferences_from_settings(settings)),
            "quiet_hours_enabled": settings.quiet_hours_enabled,
            "quiet_hours_start": settings.quiet_hours_start.isoformat()
            if settings.quiet_hours_start
            else None,
            "quiet_hours_end": settings.quiet_hours_end.isoformat()
            if settings.quiet_hours_end
            else None,
        },
        "accounts": [
            {
                "id": str(account.id),
                "broker": account.broker,
                "platform": account.platform,
                "server": account.server,
                "login_masked": account.login_masked,
                "access_level": account.access_level,
                "mode": account.mode,
                "status": account.status,
                "created_at": _iso(account.created_at),
            }
            for account in accounts
        ],
        "instances": [
            {
                "id": str(instance.id),
                "name": instance.name,
                "strategy_key": strategy.key,
                "version": version.version,
                "symbols": list(instance.symbols),
                "timeframe": instance.timeframe,
                "status": instance.status,
                "mode": instance.mode,
                "paper_status": instance.paper_status,
                "params": instance.params,
                "created_at": _iso(instance.created_at),
            }
            for instance, version, strategy in instance_rows
        ],
        "backtests": [
            {
                "id": str(run.id),
                "status": run.status,
                "created_at": _iso(run.created_at),
                "finished_at": _iso(run.finished_at),
                "summary": run.summary,
            }
            for run in backtests
        ],
        "limits": {
            "max_concurrent": limits.max_concurrent if limits else None,
            "max_years": limits.max_years if limits else None,
            "daily_quota": limits.daily_quota if limits else None,
            "overflow": limits.overflow if limits else None,
        },
    }


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _csv_bytes(rows: list[dict[str, Any]], fieldnames: list[str]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({field: _cell(row.get(field)) for field in fieldnames})
    return output.getvalue().encode("utf-8-sig")


def export_csv(payload: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    user = payload["user"]
    settings = payload["settings"]
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("user.csv", _csv_bytes([user], list(user)))
        archive.writestr(
            "consents.csv",
            _csv_bytes(
                payload["consents"],
                ["id", "kind", "version", "language", "text_hash", "accepted_at"],
            ),
        )
        archive.writestr(
            "notifications.csv",
            _csv_bytes(
                payload["notifications"],
                ["id", "type", "payload", "created_at", "deliver_after", "read_at"],
            ),
        )
        archive.writestr("settings.csv", _csv_bytes([settings], list(settings)))
        archive.writestr(
            "accounts.csv",
            _csv_bytes(
                payload["accounts"],
                [
                    "id",
                    "broker",
                    "platform",
                    "server",
                    "login_masked",
                    "access_level",
                    "mode",
                    "status",
                    "created_at",
                ],
            ),
        )
        archive.writestr(
            "instances.csv",
            _csv_bytes(
                payload["instances"],
                [
                    "id",
                    "name",
                    "strategy_key",
                    "version",
                    "symbols",
                    "timeframe",
                    "status",
                    "mode",
                    "paper_status",
                    "params",
                    "created_at",
                ],
            ),
        )
        archive.writestr(
            "backtests.csv",
            _csv_bytes(
                payload["backtests"],
                ["id", "status", "created_at", "finished_at", "summary"],
            ),
        )
        archive.writestr("limits.csv", _csv_bytes([payload["limits"]], list(payload["limits"])))
    return buffer.getvalue()


async def delete_account(
    session: AsyncSession,
    user: User,
    *,
    terminator: AccountTerminator | None = None,
) -> dict[str, int]:
    accounts = (
        await session.scalars(select(BrokerAccount).where(BrokerAccount.user_id == user.id))
    ).all()
    for account in accounts:
        if terminator is not None:
            terminator.stop(str(account.id))
    instances = await session.scalar(
        select(func.count())
        .select_from(StrategyInstance)
        .where(StrategyInstance.user_id == user.id)
    )
    backtests = await session.scalar(
        select(func.count()).select_from(BacktestRun).where(BacktestRun.user_id == user.id)
    )
    await session.execute(delete(BrokerAccount).where(BrokerAccount.user_id == user.id))
    await session.execute(delete(BacktestRun).where(BacktestRun.user_id == user.id))
    await session.execute(delete(StrategyInstance).where(StrategyInstance.user_id == user.id))
    await session.execute(delete(Notification).where(Notification.user_id == user.id))
    await session.execute(delete(Consent).where(Consent.user_id == user.id))
    await session.execute(delete(UserSettings).where(UserSettings.user_id == user.id))
    await session.execute(delete(UserLimit).where(UserLimit.user_id == user.id))
    user.status = "deleted"
    user.deleted_at = datetime.now(UTC)
    user.username = None
    await session.commit()
    return {
        "accounts": len(accounts),
        "instances": int(instances or 0),
        "backtests": int(backtests or 0),
    }
