"""Strategy manifest, content-hash and path-loading tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from smart_strategy_sdk import (
    StrategyHashError,
    StrategyLoadError,
    StrategyManifestError,
    compute_content_hash,
    load_strategy,
)

SMART_DIR = Path("packages/strategies/smart/v1_0_0")


def copy_version(tmp_path: Path) -> Path:
    target = tmp_path / "smart-v1_0_0"
    shutil.copytree(
        SMART_DIR,
        target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return target


def write_manifest(directory: Path, **overrides: Any) -> str:
    content_hash = compute_content_hash(directory)
    payload: dict[str, Any] = {
        "key": "smart",
        "name": "Smart",
        "version": "1.0.0",
        "engine": ">=1.0.0,<2.0.0",
        "entrypoint": "strategy:SmartStrategy",
        "content_hash": content_hash,
        "created_at": "2026-12-06T00:00:00Z",
        "changelog": "CHANGELOG.md",
    }
    payload.update(overrides)
    (directory / "manifest.json").write_text(json.dumps(payload), encoding="utf-8")
    return content_hash


def test_repository_manifest_is_current_and_loads() -> None:
    loaded = load_strategy(SMART_DIR)

    assert loaded.manifest.content_hash == compute_content_hash(SMART_DIR)
    assert loaded.manifest.key == "smart"
    assert loaded.manifest.version == "1.0.0"
    assert loaded.strategy.__name__ == "SmartStrategy"
    assert loaded.strategy.key == "smart"
    assert loaded.strategy.version == "1.0.0"
    assert loaded.strategy.Params().model_dump()["fast_ema"] == 20


def test_matching_hash_imports_the_entrypoint(tmp_path: Path) -> None:
    directory = copy_version(tmp_path)
    content_hash = write_manifest(directory)

    loaded = load_strategy(directory)

    assert loaded.manifest.content_hash == content_hash
    assert loaded.strategy.Params().model_dump()["slow_ema"] == 50
    assert loaded.directory == directory.resolve()


def test_modified_file_fails_the_hash_check(tmp_path: Path) -> None:
    directory = copy_version(tmp_path)
    write_manifest(directory)
    params = directory / "params.py"
    params.write_text(params.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    with pytest.raises(StrategyHashError, match="content hash mismatch"):
        load_strategy(directory)


def test_invalid_manifest_field_is_rejected(tmp_path: Path) -> None:
    directory = copy_version(tmp_path)
    write_manifest(directory, key="Smart")

    with pytest.raises(StrategyManifestError, match="invalid manifest fields"):
        load_strategy(directory)


def test_missing_entrypoint_class_is_rejected(tmp_path: Path) -> None:
    directory = copy_version(tmp_path)
    write_manifest(directory, entrypoint="strategy:Missing")

    with pytest.raises(StrategyLoadError, match="does not name a class"):
        load_strategy(directory)
