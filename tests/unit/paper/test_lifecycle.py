"""Paper lifecycle transitions, idempotency, flattening and audit."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from smart_worker.paper.lifecycle import (
    FlattenError,
    InstanceNotFound,
    InvalidTransition,
    PaperLifecycle,
    PaperSnapshot,
    PaperTransition,
    TransitionConflict,
)

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 7, 12, 30, tzinfo=UTC)


class MemoryStore:
    def __init__(self, snapshot: PaperSnapshot) -> None:
        self.snapshot = snapshot
        self.transitions: list[PaperTransition] = []
        self.conflict = False

    def load(self, instance_id: UUID) -> PaperSnapshot | None:
        if instance_id != self.snapshot.instance_id:
            return None
        return PaperSnapshot(
            instance_id=self.snapshot.instance_id,
            status=self.snapshot.status,
            virtual_balance=self.snapshot.virtual_balance,
            started_at=self.snapshot.started_at,
            state=dict(self.snapshot.state),
        )

    def apply(self, transition: PaperTransition) -> bool:
        if self.conflict or transition.expected != self.snapshot.status:
            return False
        self.transitions.append(transition)
        self.snapshot = PaperSnapshot(
            instance_id=transition.instance_id,
            status=transition.new,
            virtual_balance=transition.virtual_balance,
            started_at=transition.started_at,
            state=transition.state,
        )
        return True


def snapshot(status: str = "stopped", **state: Any) -> PaperSnapshot:
    return PaperSnapshot(
        instance_id=uuid4(),
        status=status,
        virtual_balance=Decimal("10000"),
        started_at=None,
        state=state,
    )


def test_start_sets_status_timestamp_event_and_audit() -> None:
    store = MemoryStore(snapshot(state={"resumed": True}))
    result = PaperLifecycle(store).start(store.snapshot.instance_id, at=NOW)

    assert (result.status, result.started_at) == ("running", NOW)
    transition = store.transitions[0]
    assert (transition.expected, transition.new) == ("stopped", "running")
    assert transition.event == "started"
    assert transition.payload == {"resumed": False, "at": NOW.isoformat()}
    assert transition.audit_action == "paper.start"
    assert transition.audit_diff == {"from": "stopped", "to": "running"}
    assert transition.state["resumed"] is False


def test_start_is_idempotent_and_resumes_a_paused_instance() -> None:
    store = MemoryStore(
        PaperSnapshot(
            instance_id=uuid4(),
            status="running",
            virtual_balance=Decimal("10000"),
            started_at=NOW,
            state={},
        )
    )
    lifecycle = PaperLifecycle(store)

    assert lifecycle.start(store.snapshot.instance_id, at=LATER).status == "running"
    assert store.transitions == []

    paused = PaperSnapshot(
        instance_id=store.snapshot.instance_id,
        status="paused",
        virtual_balance=Decimal("10000"),
        started_at=NOW,
        state={"positions": []},
    )
    store.snapshot = paused
    resumed = lifecycle.start(paused.instance_id, at=LATER)

    assert resumed.status == "running"
    assert resumed.started_at == NOW
    assert store.transitions[-1].payload == {"resumed": True, "at": LATER.isoformat()}


def test_pause_requires_a_running_instance_and_is_idempotent() -> None:
    store = MemoryStore(snapshot("running"))
    paused = PaperLifecycle(store).pause(store.snapshot.instance_id, at=NOW)

    assert paused.status == "paused"
    assert store.transitions[-1].event == "paused"
    assert store.transitions[-1].audit_action == "paper.pause"
    assert PaperLifecycle(store).pause(store.snapshot.instance_id, at=LATER).status == "paused"
    assert len(store.transitions) == 1

    store.snapshot = PaperSnapshot(
        instance_id=store.snapshot.instance_id,
        status="stopped",
        virtual_balance=Decimal("10000"),
        started_at=NOW,
        state={},
    )
    with pytest.raises(InvalidTransition, match="cannot pause a stopped"):
        PaperLifecycle(store).pause(store.snapshot.instance_id)


def test_stop_flattens_open_positions_before_marking_stopped() -> None:
    store = MemoryStore(
        snapshot(
            "paused",
            positions=[
                {"position_id": "pos-1", "symbol": "EURUSD", "side": "buy"},
                {"position_id": "pos-2", "symbol": "GBPUSD", "side": "sell"},
            ],
        )
    )
    closed: list[tuple[str, Decimal]] = []

    def close(position: dict[str, Any], mark: Decimal) -> dict[str, Any]:
        closed.append((position["position_id"], mark))
        return {"position_id": position["position_id"], "realized_pnl": str(mark - Decimal(1))}

    result = PaperLifecycle(store).stop(
        store.snapshot.instance_id,
        at=NOW,
        marks={"EURUSD": "1.10", "GBPUSD": Decimal("1.25")},
        close_position=close,
    )

    assert result.status == "stopped"
    assert result.state["positions"] == []
    assert closed == [("pos-1", Decimal("1.10")), ("pos-2", Decimal("1.25"))]
    flatten = result.state["last_flatten"]
    assert flatten["reason"] == "stopped"
    assert flatten["at"] == NOW.isoformat()
    assert [item["position_id"] for item in flatten["closed"]] == ["pos-1", "pos-2"]
    transition = store.transitions[-1]
    assert transition.event == "stopped"
    assert transition.payload == {"closed_positions": 2, "at": NOW.isoformat()}
    assert transition.audit_action == "paper.stop"


def test_stop_without_positions_needs_no_handler_and_is_idempotent() -> None:
    store = MemoryStore(snapshot("running", positions=[]))
    lifecycle = PaperLifecycle(store)

    lifecycle.stop(store.snapshot.instance_id, at=NOW)
    lifecycle.stop(store.snapshot.instance_id, at=LATER)

    assert len(store.transitions) == 1
    assert store.transitions[0].payload == {
        "closed_positions": 0,
        "at": NOW.isoformat(),
    }


def test_stop_refuses_to_drop_positions_without_marks_or_handler() -> None:
    store = MemoryStore(
        snapshot("running", positions=[{"position_id": "pos-1", "symbol": "EURUSD"}])
    )
    lifecycle = PaperLifecycle(store)

    with pytest.raises(FlattenError, match="close position handler"):
        lifecycle.stop(store.snapshot.instance_id, at=NOW)
    with pytest.raises(FlattenError, match="missing mark price for EURUSD"):
        lifecycle.stop(
            store.snapshot.instance_id,
            at=NOW,
            close_position=lambda position, mark: position,
        )

    assert store.transitions == []
    assert len(store.snapshot.state["positions"]) == 1


def test_missing_instance_is_typed() -> None:
    store = MemoryStore(snapshot())
    with pytest.raises(InstanceNotFound):
        PaperLifecycle(store).start(uuid4())


def test_stale_expected_status_raises_conflict() -> None:
    store = MemoryStore(snapshot())
    store.conflict = True
    with pytest.raises(TransitionConflict, match=r"paper\.start"):
        PaperLifecycle(store).start(store.snapshot.instance_id, at=NOW)


def test_naive_timestamp_is_rejected() -> None:
    store = MemoryStore(snapshot())
    naive = datetime.fromisoformat("2026-12-07T12:00:00")
    with pytest.raises(ValueError, match="timezone-aware"):
        PaperLifecycle(store).start(store.snapshot.instance_id, at=naive)
