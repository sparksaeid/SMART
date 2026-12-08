"""Strategy publish verification checks tests, identity and content hash."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from smart_api.services.strategy_verify import (
    StrategyVerificationError,
    verify_strategy,
)
from smart_strategy_sdk import load_strategy

ROOT = Path("packages/strategies")
SMART = ROOT / "smart" / "v1_0_0"


def completed(returncode: int) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=[],
        returncode=returncode,
        stdout="ok" if returncode == 0 else "failed",
        stderr="",
    )


def test_verify_strategy_accepts_a_matching_clean_draft() -> None:
    loaded = load_strategy(SMART)
    calls: list[list[str]] = []

    def runner(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        calls.append(command)
        return completed(0)

    verify_strategy(
        loaded.manifest.key,
        loaded.manifest.version,
        loaded.manifest.content_hash,
        root=ROOT,
        runner=runner,
    )
    assert calls
    assert "tests/golden" in calls[0]


def test_verify_strategy_blocks_failed_checks_and_hash_mismatch() -> None:
    loaded = load_strategy(SMART)

    def failing(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del command, kwargs
        return completed(1)

    with pytest.raises(StrategyVerificationError, match="strategy checks failed"):
        verify_strategy(
            loaded.manifest.key,
            loaded.manifest.version,
            loaded.manifest.content_hash,
            root=ROOT,
            runner=failing,
        )

    with pytest.raises(StrategyVerificationError, match="content hash"):
        verify_strategy(
            loaded.manifest.key,
            loaded.manifest.version,
            "sha256:" + "0" * 64,
            root=ROOT,
            runner=lambda *args, **kwargs: completed(0),
        )
