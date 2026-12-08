"""SemVer, publish and compatibility rules."""

from __future__ import annotations

import pytest
from smart_strategy_sdk.versioning import (
    VersioningError,
    check_publish,
    is_compatible_update,
    parse_semver,
)

HASH = "sha256:" + "a" * 64


@pytest.mark.parametrize("value", ["1.0.0", "0.1.0", "10.20.30", "1.2.3-rc.1", "1.2.3-beta.2"])
def test_valid_semver_values(value: str) -> None:
    assert str(parse_semver(value)) == value


@pytest.mark.parametrize("value", ["1.0", "v1.0.0", "01.0.0", "1.0.0-", "1.0.0.0", "1.0.x"])
def test_invalid_semver_values(value: str) -> None:
    with pytest.raises(VersioningError, match="SemVer"):
        parse_semver(value)


def test_semver_ordering_handles_prerelease() -> None:
    assert parse_semver("1.0.0-rc.1") < parse_semver("1.0.0")
    assert parse_semver("1.0.0-alpha") < parse_semver("1.0.0-beta")
    assert parse_semver("1.0.0-beta.2") < parse_semver("1.0.0-beta.10")
    assert parse_semver("1.9.9") < parse_semver("2.0.0")


def test_publish_requires_hash_order_and_compatible_engine() -> None:
    first = check_publish(
        version="1.0.0",
        content_hash=HASH,
        min_engine_version="1.0.0",
        engine_version="1.0.0",
    )
    assert first.compatible is True and first.breaking is False

    with pytest.raises(VersioningError, match="content_hash"):
        check_publish(
            version="1.0.0",
            content_hash="not-a-hash",
            min_engine_version="1.0.0",
            engine_version="1.0.0",
        )
    with pytest.raises(VersioningError, match="greater than"):
        check_publish(
            version="0.9.0",
            content_hash=HASH,
            min_engine_version="1.0.0",
            engine_version="1.0.0",
            previous="1.0.0",
        )
    with pytest.raises(VersioningError, match="engine is older"):
        check_publish(
            version="1.1.0",
            content_hash=HASH,
            min_engine_version="2.0.0",
            engine_version="1.0.0",
        )
    major = check_publish(
        version="2.0.0",
        content_hash=HASH,
        min_engine_version="1.0.0",
        engine_version="1.0.0",
        previous="1.9.0",
    )
    assert major.breaking is True


def test_update_compatibility() -> None:
    assert is_compatible_update(
        "1.0.0",
        "1.2.0",
        engine_version="1.0.0",
        min_engine_version="1.0.0",
    ).compatible
    assert not is_compatible_update(
        "1.0.0",
        "2.0.0",
        engine_version="1.0.0",
        min_engine_version="1.0.0",
    ).compatible
    assert not is_compatible_update(
        "1.0.0",
        "1.1.0",
        engine_version="1.0.0",
        min_engine_version="2.0.0",
    ).compatible
    assert not is_compatible_update(
        "1.0.0",
        "1.0.0",
        engine_version="1.0.0",
        min_engine_version="1.0.0",
    ).compatible
