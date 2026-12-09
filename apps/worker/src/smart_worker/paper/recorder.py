"""Persist paper fills and equity into the shared trade/equity tables."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from smart_engine.events import Event, EventType
from smart_engine.types import AccountSnapshot, Side, SymbolSpec
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from smart_worker.jobs.notify import NotificationPreferences, decide_notification
from smart_worker.jobs.repository import sync_database_url
from smart_worker.paper.runner import PaperRunResult

SOURCE = "paper"
PROFIT_QUANTUM = Decimal("0.00001")


class RecorderError(RuntimeError):
    """The event stream cannot be represented as shared trades."""


@dataclass(frozen=True, slots=True)
class RecordedPaper:
    closed_trades: int
    equity_points: int
    realized_profit: Decimal


class PaperRecorder:
    def __init__(self, database_url: str, *, engine: Engine | None = None) -> None:
        self._engine = engine or create_engine(sync_database_url(database_url), pool_pre_ping=True)

    def record(
        self,
        *,
        instance_id: UUID,
        user_id: UUID,
        result: PaperRunResult,
        spec: SymbolSpec,
    ) -> RecordedPaper:
        if result.source != SOURCE:
            raise RecorderError("only paper results can be recorded")
        closed = 0
        with self._engine.begin() as connection:
            for event in result.events:
                if event.event_type is EventType.FILL:
                    closed += self._fill(connection, instance_id, user_id, event, spec)
            for snapshot in result.snapshots:
                self._equity(connection, instance_id, user_id, snapshot.as_of, snapshot)
        return RecordedPaper(
            closed_trades=closed,
            equity_points=len(result.snapshots),
            realized_profit=self.reconcile(instance_id),
        )

    def flatten(
        self,
        *,
        instance_id: UUID,
        user_id: UUID,
        price: Decimal,
        at: datetime,
        spec: SymbolSpec,
    ) -> int:
        """Close every open paper trade at one price; used by emergency stop."""
        closed = 0
        with self._engine.begin() as connection:
            rows = (
                connection.execute(
                    text(
                        "SELECT id, ticket, side, volume, open_price, commission, swap, symbol "
                        "FROM trades WHERE instance_id = :instance_id AND source = :source "
                        "AND close_time IS NULL"
                    ),
                    {"instance_id": instance_id, "source": SOURCE},
                )
                .mappings()
                .all()
            )
            for row in rows:
                if str(row["symbol"]) != spec.symbol:
                    raise RecorderError("flatten symbol does not match the runner spec")
                volume = Decimal(str(row["volume"]))
                entry = Decimal(str(row["open_price"]))
                direction = Decimal(1) if str(row["side"]) == Side.BUY.value else Decimal(-1)
                gross = (price - entry) * volume * spec.contract_size * direction
                profit = (
                    gross - Decimal(str(row["commission"])) - Decimal(str(row["swap"]))
                ).quantize(PROFIT_QUANTUM)
                connection.execute(
                    text(
                        "UPDATE trades SET close_time = :close_time, close_price = :close_price, "
                        "profit = :profit, tags = jsonb_build_object('flattened', 'true'), "
                        "updated_at = now() WHERE id = :id"
                    ),
                    {
                        "id": row["id"],
                        "close_time": at,
                        "close_price": price,
                        "profit": profit,
                    },
                )
                self._notify(
                    connection,
                    user_id,
                    "position_closed",
                    {
                        "instance_id": str(instance_id),
                        "symbol": spec.symbol,
                        "side": str(row["side"]),
                        "volume": str(volume),
                        "price": str(price),
                        "profit": str(profit),
                    },
                    at,
                )
                closed += 1
        return closed

    def _fill(
        self,
        connection: Connection,
        instance_id: UUID,
        user_id: UUID,
        event: Event,
        spec: SymbolSpec,
    ) -> int:
        payload = event.payload
        ticket = str(payload["order_id"])
        side = Side(str(payload["side"]))
        volume = Decimal(str(payload["quantity"]))
        price = Decimal(str(payload["price"]))
        commission = Decimal(str(payload.get("commission", 0)))
        swap = Decimal(str(payload.get("swap", 0)))
        occurred = event.occurred_at
        if spec.symbol != str(payload["symbol"]):
            raise RecorderError("fill symbol does not match the runner spec")

        replay = connection.execute(
            text(
                "SELECT id FROM trades WHERE instance_id = :instance_id "
                "AND (ticket = :ticket OR tags ->> 'close_ticket' = :ticket)"
            ),
            {"instance_id": instance_id, "ticket": ticket},
        ).first()
        if replay is not None:
            return 0

        open_row = (
            connection.execute(
                text(
                    "SELECT id, side, volume, open_price, commission, swap FROM trades "
                    "WHERE instance_id = :instance_id AND symbol = :symbol "
                    "AND source = :source AND close_time IS NULL "
                    "ORDER BY open_time DESC LIMIT 1"
                ),
                {
                    "instance_id": instance_id,
                    "symbol": spec.symbol,
                    "source": SOURCE,
                },
            )
            .mappings()
            .first()
        )
        if open_row is None:
            connection.execute(
                text(
                    "INSERT INTO trades (id, user_id, instance_id, source, ticket, symbol, "
                    "side, volume, open_time, open_price, commission, swap, tags, "
                    "created_at, updated_at) VALUES (:id, :user_id, :instance_id, :source, "
                    ":ticket, :symbol, :side, :volume, :open_time, :open_price, "
                    ":commission, :swap, '{}'::jsonb, now(), now())"
                ),
                {
                    "id": uuid.uuid4(),
                    "user_id": user_id,
                    "instance_id": instance_id,
                    "source": SOURCE,
                    "ticket": ticket,
                    "symbol": spec.symbol,
                    "side": side.value,
                    "volume": volume,
                    "open_time": occurred,
                    "open_price": price,
                    "commission": commission,
                    "swap": swap,
                },
            )
            self._notify(
                connection,
                user_id,
                "position_opened",
                {
                    "instance_id": str(instance_id),
                    "ticket": ticket,
                    "symbol": spec.symbol,
                    "side": side.value,
                    "volume": str(volume),
                    "price": str(price),
                },
                occurred,
            )
            return 0

        if str(open_row["side"]) == side.value:
            raise RecorderError("scale-in fills are not supported yet")
        open_volume = Decimal(str(open_row["volume"]))
        if volume != open_volume:
            raise RecorderError("partial closes are not supported yet")
        entry = Decimal(str(open_row["open_price"]))
        direction = Decimal(1) if str(open_row["side"]) == Side.BUY.value else Decimal(-1)
        gross = (price - entry) * volume * spec.contract_size * direction
        total_commission = Decimal(str(open_row["commission"])) + commission
        total_swap = Decimal(str(open_row["swap"])) + swap
        profit = (gross - total_commission - total_swap).quantize(PROFIT_QUANTUM)
        connection.execute(
            text(
                "UPDATE trades SET close_time = :close_time, close_price = :close_price, "
                "commission = :commission, swap = :swap, profit = :profit, "
                "tags = jsonb_build_object('close_ticket', CAST(:close_ticket AS text)), "
                "updated_at = now() WHERE id = :id"
            ),
            {
                "id": open_row["id"],
                "close_time": occurred,
                "close_price": price,
                "commission": total_commission,
                "swap": total_swap,
                "profit": profit,
                "close_ticket": ticket,
            },
        )
        self._notify(
            connection,
            user_id,
            "position_closed",
            {
                "instance_id": str(instance_id),
                "symbol": spec.symbol,
                "side": str(open_row["side"]),
                "volume": str(volume),
                "price": str(price),
                "profit": str(profit),
            },
            occurred,
        )
        return 1

    def _notify(
        self,
        connection: Connection,
        user_id: UUID,
        notification_type: str,
        payload: dict[str, Any],
        occurred: datetime,
    ) -> None:
        row = (
            connection.execute(
                text(
                    "SELECT us.notification_types, us.quiet_hours_enabled, "
                    "us.quiet_hours_start, us.quiet_hours_end, u.timezone "
                    "FROM users u LEFT JOIN user_settings us ON us.user_id = u.id "
                    "WHERE u.id = :user_id"
                ),
                {"user_id": user_id},
            )
            .mappings()
            .first()
        )
        preferences = NotificationPreferences(
            types=dict(row["notification_types"]) if row and row["notification_types"] else {},
            quiet_hours_enabled=bool(row["quiet_hours_enabled"]) if row else False,
            quiet_hours_start=row["quiet_hours_start"] if row else None,
            quiet_hours_end=row["quiet_hours_end"] if row else None,
            timezone=str(row["timezone"]) if row else "UTC",
        )
        decision = decide_notification(preferences, notification_type, occurred)
        if decision.action == "suppressed":
            return
        connection.execute(
            text(
                "INSERT INTO notifications (id, user_id, type, payload, deliver_after, "
                "created_at, updated_at) VALUES (:id, :user_id, :type, "
                "CAST(:payload AS jsonb), :deliver_after, now(), now())"
            ),
            {
                "id": uuid.uuid4(),
                "user_id": user_id,
                "type": notification_type,
                "payload": json.dumps(payload),
                "deliver_after": decision.deliver_after,
            },
        )

    def _equity(
        self,
        connection: Connection,
        instance_id: UUID,
        user_id: UUID,
        recorded_at: datetime,
        snapshot: AccountSnapshot,
    ) -> None:
        connection.execute(
            text(
                "INSERT INTO equity_points (id, user_id, instance_id, source, recorded_at, "
                "balance, equity, created_at, updated_at) VALUES (:id, :user_id, :instance_id, "
                ":source, :recorded_at, :balance, :equity, now(), now()) "
                "ON CONFLICT (instance_id, recorded_at, source) DO UPDATE SET "
                "balance = excluded.balance, equity = excluded.equity, updated_at = now()"
            ),
            {
                "id": uuid.uuid4(),
                "user_id": user_id,
                "instance_id": instance_id,
                "source": SOURCE,
                "recorded_at": recorded_at,
                "balance": snapshot.balance,
                "equity": snapshot.equity,
            },
        )

    def reconcile(self, instance_id: UUID) -> Decimal:
        with self._engine.connect() as connection:
            total = connection.execute(
                text(
                    "SELECT COALESCE(SUM(profit), 0) FROM trades "
                    "WHERE instance_id = :instance_id AND close_time IS NOT NULL"
                ),
                {"instance_id": instance_id},
            ).scalar_one()
        return Decimal(str(total))

    def counts(self, instance_id: UUID) -> tuple[int, int]:
        with self._engine.connect() as connection:
            trades = connection.execute(
                text("SELECT COUNT(*) FROM trades WHERE instance_id = :instance_id"),
                {"instance_id": instance_id},
            ).scalar_one()
            points = connection.execute(
                text("SELECT COUNT(*) FROM equity_points WHERE instance_id = :instance_id"),
                {"instance_id": instance_id},
            ).scalar_one()
        return int(trades), int(points)

    def close(self) -> None:
        self._engine.dispose()
