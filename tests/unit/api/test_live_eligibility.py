"""Pure live eligibility rules for paper instances."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from smart_api.models.strategy_instance import StrategyInstance
from smart_api.services.live_eligibility import CHECKLIST_VERSION, evaluate

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def instance(**overrides: object) -> StrategyInstance:
    values: dict[str, object] = {
        "id": uuid4(),
        "user_id": uuid4(),
        "strategy_version_id": uuid4(),
        "name": "Paper",
        "params": {},
        "symbols": ["EURUSD"],
        "timeframe": "M15",
        "status": "active",
        "mode": "paper",
        "paper_status": "stopped",
        "paper_run_seconds": Decimal("0"),
    }
    values.update(overrides)
    return StrategyInstance(**values)


def test_fresh_instance_reports_every_missing_item() -> None:
    result = evaluate(
        instance(),
        risk_disclosure_accepted=False,
        min_paper_days=7,
        now=NOW,
    )

    assert result.eligible is False
    assert result.paper_days == 0
    assert result.remaining_days == 7
    assert result.missing_items == ("paper_days", "checklist", "risk_disclosure")


def test_seven_days_checklist_and_risk_make_it_eligible() -> None:
    result = evaluate(
        instance(
            paper_run_seconds=Decimal("604800"),
            live_checklist_version=CHECKLIST_VERSION,
            live_checklist_accepted_at=NOW,
        ),
        risk_disclosure_accepted=True,
        min_paper_days=7,
        now=NOW,
    )

    assert result.eligible is True
    assert result.paper_days == 7
    assert result.remaining_days == 0
    assert result.missing_items == ()
    assert result.checklist_accepted is True


def test_running_time_counts_towards_the_gate() -> None:
    result = evaluate(
        instance(
            paper_status="running",
            paper_run_seconds=Decimal("518400"),
            paper_run_since=NOW - timedelta(days=1),
        ),
        risk_disclosure_accepted=True,
        min_paper_days=7,
        now=NOW,
    )

    assert result.paper_days == 7
    assert result.missing_items == ("checklist",)


def test_outdated_checklist_does_not_count() -> None:
    result = evaluate(
        instance(
            paper_run_seconds=Decimal("604800"),
            live_checklist_version="0",
            live_checklist_accepted_at=NOW,
        ),
        risk_disclosure_accepted=True,
        min_paper_days=7,
        now=NOW,
    )

    assert result.checklist_accepted is False
    assert result.missing_items == ("checklist",)
    assert result.remaining_days == 0
