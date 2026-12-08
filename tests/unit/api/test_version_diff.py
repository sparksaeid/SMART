"""Update card and parameter diff fixtures."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from smart_api.models.strategy import StrategyVersion
from smart_api.services.version_diff import build_update, diff_params, latest_compatible

SCHEMA = {
    "type": "object",
    "properties": {
        "lookback": {"type": "integer"},
        "enabled": {"type": "boolean"},
        "old_name": {"type": "string"},
        "old_fast": {"type": "integer"},
    },
}
NEW_SCHEMA = {
    "type": "object",
    "properties": {
        "lookback": {"type": "integer"},
        "enabled": {"type": "boolean"},
        "threshold": {"type": "number"},
        "fast": {"type": "integer", "x-renamed-from": "old_fast"},
    },
}


def version(
    number: str,
    *,
    schema: Any = SCHEMA,
    defaults: Any = None,
    engine: str = "1.0.0",
    status: str = "published",
) -> StrategyVersion:
    return StrategyVersion(
        id=uuid4(),
        strategy_id=uuid4(),
        version=number,
        status=status,
        published_at=datetime(2026, 12, 8, 12, 0, tzinfo=UTC) if status == "published" else None,
        changelog_en=f"{number} changes",
        changelog_fa=f"تغییرات {number}",
        params_schema=schema,
        defaults=defaults or {},
        min_engine_version=engine,
        content_hash="sha256:" + "a" * 64,
    )


def test_diff_reports_added_removed_changed_and_renamed() -> None:
    changes = diff_params(
        SCHEMA,
        {"lookback": 20, "enabled": True, "old_name": "x", "old_fast": 10},
        NEW_SCHEMA,
        {"lookback": 30, "enabled": True, "threshold": 0.5, "fast": 12},
    )
    by_key = {change.key: change for change in changes}

    assert by_key["threshold"].kind == "added"
    assert by_key["lookback"].kind == "changed"
    assert by_key["fast"].kind == "changed"
    assert by_key["fast"].old_key == "old_fast"
    assert by_key["old_name"].kind == "removed"
    assert "enabled" not in by_key


def test_latest_compatible_skips_major_and_old_engine() -> None:
    versions = [
        version("1.0.0"),
        version("1.2.0"),
        version("1.1.0"),
        version("2.0.0"),
        version("1.3.0", engine="2.0.0"),
        version("1.4.0", status="draft"),
    ]
    chosen = latest_compatible(versions, current="1.0.0", engine_version="1.0.0")

    assert chosen is not None
    assert chosen.version == "1.2.0"


def test_update_card_shows_breaking_and_compatible_cases() -> None:
    current = version("1.0.0", defaults={"lookback": 20})
    candidate = version(
        "1.2.0",
        schema=NEW_SCHEMA,
        defaults={"lookback": 30, "threshold": 0.5, "fast": 12},
    )
    card = build_update(current, candidate, engine_version="1.0.0")
    assert card.available is True
    assert card.breaking is False
    assert card.latest_version == "1.2.0"
    assert card.changelog_en == "1.2.0 changes"
    assert card.changelog_fa == "تغییرات 1.2.0"
    assert {change.kind for change in card.changes} >= {"added", "changed", "removed"}

    major = build_update(current, version("2.0.0"), engine_version="1.0.0")
    assert major.available is False
    assert major.breaking is True
