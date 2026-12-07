"""Validated paper instance lifecycle with a flat-on-stop guarantee."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

PAPER_STATUSES = ("running", "paused", "stopped")

ClosePosition = Callable[[dict[str, Any], Decimal], dict[str, Any]]


class PaperLifecycleError(RuntimeError):
    """Base class for lifecycle failures."""


class InstanceNotFound(PaperLifecycleError):
    """The instance does not exist for this tenant."""


class InvalidTransition(PaperLifecycleError):
    """The requested action is not allowed from the current status."""

    def __init__(self, action: str, current: str) -> None:
        super().__init__(f"cannot {action} a {current} paper instance")
        self.action = action
        self.current = current


class TransitionConflict(PaperLifecycleError):
    """Another writer changed the instance before this transition applied."""


class FlattenError(PaperLifecycleError):
    """The simulated book cannot be flattened safely."""


@dataclass(frozen=True, slots=True)
class PaperSnapshot:
    instance_id: UUID
    status: str
    virtual_balance: Decimal
    started_at: datetime | None
    state: dict[str, Any]


@dataclass(frozen=True, slots=True)
class PaperTransition:
    """One atomic status/state/event/audit write guarded by the expected status."""

    instance_id: UUID
    expected: str
    new: str
    virtual_balance: Decimal
    started_at: datetime | None
    state: dict[str, Any]
    event: str
    payload: dict[str, Any]
    audit_action: str
    audit_diff: dict[str, Any]


class PaperStore(Protocol):
    def load(self, instance_id: UUID) -> PaperSnapshot | None: ...

    def apply(self, transition: PaperTransition) -> bool:
        """Persist status, state, event and audit; False if expected status is stale."""
        ...


class PaperLifecycle:
    def __init__(self, store: PaperStore) -> None:
        self._store = store

    def start(self, instance_id: UUID, *, at: datetime | None = None) -> PaperSnapshot:
        snapshot = self._load(instance_id)
        if snapshot.status == "running":
            return snapshot
        if snapshot.status not in {"stopped", "paused"}:
            raise InvalidTransition("start", snapshot.status)
        resumed = snapshot.status == "paused"
        now = _timestamp(at)
        state = dict(snapshot.state)
        state["resumed"] = resumed
        return self._apply(
            snapshot,
            new="running",
            state=state,
            started_at=snapshot.started_at or now,
            event="started",
            payload={"resumed": resumed},
            audit_action="paper.start",
            at=now,
        )

    def pause(self, instance_id: UUID, *, at: datetime | None = None) -> PaperSnapshot:
        snapshot = self._load(instance_id)
        if snapshot.status == "paused":
            return snapshot
        if snapshot.status != "running":
            raise InvalidTransition("pause", snapshot.status)
        return self._apply(
            snapshot,
            new="paused",
            state=dict(snapshot.state),
            started_at=snapshot.started_at,
            event="paused",
            payload={},
            audit_action="paper.pause",
            at=_timestamp(at),
        )

    def stop(
        self,
        instance_id: UUID,
        *,
        at: datetime | None = None,
        marks: Mapping[str, Decimal | str] | None = None,
        close_position: ClosePosition | None = None,
    ) -> PaperSnapshot:
        snapshot = self._load(instance_id)
        if snapshot.status == "stopped":
            return snapshot
        now = _timestamp(at)
        state, closed = _flatten(snapshot.state, now, marks or {}, close_position)
        return self._apply(
            snapshot,
            new="stopped",
            state=state,
            started_at=snapshot.started_at,
            event="stopped",
            payload={"closed_positions": len(closed)},
            audit_action="paper.stop",
            at=now,
        )

    def _load(self, instance_id: UUID) -> PaperSnapshot:
        snapshot = self._store.load(instance_id)
        if snapshot is None:
            raise InstanceNotFound(str(instance_id))
        return snapshot

    def _apply(
        self,
        snapshot: PaperSnapshot,
        *,
        new: str,
        state: dict[str, Any],
        started_at: datetime | None,
        event: str,
        payload: dict[str, Any],
        audit_action: str,
        at: datetime,
    ) -> PaperSnapshot:
        transition = PaperTransition(
            instance_id=snapshot.instance_id,
            expected=snapshot.status,
            new=new,
            virtual_balance=snapshot.virtual_balance,
            started_at=started_at,
            state=state,
            event=event,
            payload={**payload, "at": at.isoformat()},
            audit_action=audit_action,
            audit_diff={"from": snapshot.status, "to": new},
        )
        if not self._store.apply(transition):
            raise TransitionConflict(f"{snapshot.instance_id} changed during {audit_action}")
        return PaperSnapshot(
            instance_id=snapshot.instance_id,
            status=new,
            virtual_balance=snapshot.virtual_balance,
            started_at=started_at,
            state=state,
        )


def _flatten(
    state: dict[str, Any],
    at: datetime,
    marks: Mapping[str, Decimal | str],
    close_position: ClosePosition | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    positions = list(state.get("positions") or [])
    if not positions:
        return dict(state), []
    if close_position is None:
        raise FlattenError("open paper positions require a close position handler")
    closed: list[dict[str, Any]] = []
    for position in positions:
        symbol = str(position.get("symbol", ""))
        if symbol not in marks:
            raise FlattenError(f"missing mark price for {symbol or 'position'}")
        closed.append(close_position(position, Decimal(str(marks[symbol]))))
    flattened = dict(state)
    flattened["positions"] = []
    flattened["last_flatten"] = {
        "at": at.isoformat(),
        "reason": "stopped",
        "closed": closed,
    }
    return flattened, closed


def _timestamp(value: datetime | None) -> datetime:
    now = value or datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError("paper transition timestamps must be timezone-aware")
    return now
