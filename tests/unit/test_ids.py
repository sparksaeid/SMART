"""Unit tests for the UUID v7 primary-key generator."""

from __future__ import annotations

import time
import uuid

from smart_core.ids import uuid7


def test_uuid7_version_and_variant() -> None:
    value = uuid7()
    assert value.version == 7
    assert value.variant == uuid.RFC_4122


def test_uuid7_timestamp_is_current_milliseconds() -> None:
    before = int(time.time() * 1000)
    value = uuid7()
    after = int(time.time() * 1000)

    timestamp_ms = (value.int >> 80) & ((1 << 48) - 1)
    assert before <= timestamp_ms <= after


def test_uuid7_values_are_unique() -> None:
    values = {uuid7() for _ in range(1_000)}
    assert len(values) == 1_000
