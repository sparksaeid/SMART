"""Durable paper checkpoints and a lease that allows one runner per instance."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from smart_engine.types import Candle, Timeframe
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from smart_worker.jobs.repository import sync_database_url

CHECKPOINT_VERSION = 1


@dataclass(frozen=True, slots=True)
class PaperCheckpoint:
    symbol: str
    timeframe: str
    bars: tuple[Candle, ...]
    partial: dict[str, Any] | None
    last_bar_open: datetime | None
    version: int = CHECKPOINT_VERSION

    def to_payload(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "bars": [_candle_payload(candle) for candle in self.bars],
            "partial": self.partial,
            "last_bar_open": _text(self.last_bar_open),
        }

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> PaperCheckpoint:
        if payload.get("version") != CHECKPOINT_VERSION:
            raise ValueError("unsupported paper checkpoint version")
        bars = tuple(_candle(item) for item in payload.get("bars", []))
        last = _moment(payload.get("last_bar_open"))
        if bars and last != bars[-1].open_time:
            raise ValueError("last bar does not match checkpoint history")
        if not bars and last is not None:
            raise ValueError("checkpoint has a last bar without history")
        return cls(
            symbol=str(payload["symbol"]).upper(),
            timeframe=str(payload["timeframe"]),
            bars=bars,
            partial=payload.get("partial"),
            last_bar_open=last,
        )


class PaperStateStore(Protocol):
    def load(self, instance_id: UUID) -> dict[str, Any] | None: ...

    def save(self, instance_id: UUID, state: dict[str, Any], owner: str) -> bool: ...


class LeaseStore(Protocol):
    def acquire(
        self,
        instance_id: UUID,
        owner: str,
        ttl_seconds: int,
        *,
        now: datetime | None = None,
    ) -> bool: ...

    def renew(
        self,
        instance_id: UUID,
        owner: str,
        ttl_seconds: int,
        *,
        now: datetime | None = None,
    ) -> bool: ...

    def release(self, instance_id: UUID, owner: str) -> None: ...


class PaperLease:
    def __init__(
        self,
        store: LeaseStore,
        instance_id: UUID,
        owner: str,
        *,
        ttl_seconds: int = 60,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("lease ttl must be positive")
        self._store = store
        self._instance_id = instance_id
        self._owner = owner
        self._ttl = ttl_seconds
        self._clock = clock or (lambda: datetime.now(UTC))

    def acquire(self) -> bool:
        return self._store.acquire(self._instance_id, self._owner, self._ttl, now=self._clock())

    def heartbeat(self) -> bool:
        return self._store.renew(self._instance_id, self._owner, self._ttl, now=self._clock())

    def release(self) -> None:
        self._store.release(self._instance_id, self._owner)


class DatabasePaperStateStore:
    def __init__(self, database_url: str, *, engine: Engine | None = None) -> None:
        self._engine = engine or create_engine(sync_database_url(database_url), pool_pre_ping=True)

    def load(self, instance_id: UUID) -> dict[str, Any] | None:
        with self._engine.connect() as connection:
            state = connection.execute(
                text("SELECT paper_state FROM strategy_instances WHERE id = :id"),
                {"id": instance_id},
            ).scalar_one_or_none()
        return dict(state) if state is not None else None

    def save(self, instance_id: UUID, state: dict[str, Any], owner: str) -> bool:
        with self._engine.begin() as connection:
            updated = connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_state = CAST(:state AS jsonb), "
                    "updated_at = now() WHERE id = :id AND paper_lease_owner = :owner "
                    "RETURNING id"
                ),
                {"id": instance_id, "owner": owner, "state": json.dumps(state)},
            ).first()
        return updated is not None

    def acquire(
        self,
        instance_id: UUID,
        owner: str,
        ttl_seconds: int,
        *,
        now: datetime | None = None,
    ) -> bool:
        moment = now or datetime.now(UTC)
        with self._engine.begin() as connection:
            updated = connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_lease_owner = :owner, "
                    "paper_lease_until = :until, updated_at = now() WHERE id = :id "
                    "AND (paper_lease_owner IS NULL OR paper_lease_owner = :owner "
                    "OR paper_lease_until < :now) RETURNING id"
                ),
                {
                    "id": instance_id,
                    "owner": owner,
                    "until": moment + timedelta(seconds=ttl_seconds),
                    "now": moment,
                },
            ).first()
        return updated is not None

    def renew(
        self,
        instance_id: UUID,
        owner: str,
        ttl_seconds: int,
        *,
        now: datetime | None = None,
    ) -> bool:
        moment = now or datetime.now(UTC)
        with self._engine.begin() as connection:
            updated = connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_lease_until = :until, "
                    "updated_at = now() WHERE id = :id AND paper_lease_owner = :owner "
                    "RETURNING id"
                ),
                {
                    "id": instance_id,
                    "owner": owner,
                    "until": moment + timedelta(seconds=ttl_seconds),
                },
            ).first()
        return updated is not None

    def release(self, instance_id: UUID, owner: str) -> None:
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_lease_owner = NULL, "
                    "paper_lease_until = NULL, updated_at = now() "
                    "WHERE id = :id AND paper_lease_owner = :owner"
                ),
                {"id": instance_id, "owner": owner},
            )

    def close(self) -> None:
        self._engine.dispose()


def _candle_payload(candle: Candle) -> dict[str, Any]:
    return {
        "symbol": candle.symbol,
        "timeframe": candle.timeframe.value,
        "open_time": candle.open_time.isoformat(),
        "open": str(candle.open),
        "high": str(candle.high),
        "low": str(candle.low),
        "close": str(candle.close),
        "tick_volume": candle.tick_volume,
        "spread": _text(candle.spread),
    }


def _candle(payload: dict[str, Any]) -> Candle:
    return Candle(
        symbol=str(payload["symbol"]),
        timeframe=Timeframe(str(payload["timeframe"])),
        open_time=_required_moment(payload["open_time"]),
        open=Decimal(str(payload["open"])),
        high=Decimal(str(payload["high"])),
        low=Decimal(str(payload["low"])),
        close=Decimal(str(payload["close"])),
        tick_volume=int(payload.get("tick_volume", 0)),
        spread=payload.get("spread"),
    )


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def _moment(value: Any) -> datetime | None:
    if value is None:
        return None
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if moment.tzinfo is None:
        raise ValueError("checkpoint timestamps must be timezone-aware")
    return moment.astimezone(UTC)


def _required_moment(value: Any) -> datetime:
    moment = _moment(value)
    if moment is None:
        raise ValueError("checkpoint timestamp is required")
    return moment
