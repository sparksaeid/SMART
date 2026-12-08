"""Verify a strategy draft against tests, the golden run and its content hash."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from smart_strategy_sdk import load_strategy

CHECK_COMMAND = (
    sys.executable,
    "-m",
    "pytest",
    "tests/unit/strategies",
    "tests/golden",
    "-q",
)


class StrategyVerificationError(RuntimeError):
    """The draft did not pass the publish checks."""


def verify_strategy(
    key: str,
    version: str,
    expected_hash: str,
    *,
    root: Path,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> None:
    completed = runner(
        list(CHECK_COMMAND),
        capture_output=True,
        text=True,
        timeout=180,
    )
    if completed.returncode != 0:
        output = f"{completed.stdout}\n{completed.stderr}"[-500:]
        raise StrategyVerificationError(f"strategy checks failed:\n{output}")
    directory = root / key / f"v{version.replace('.', '_')}"
    try:
        loaded = load_strategy(directory)
    except Exception as exc:
        raise StrategyVerificationError(str(exc)) from exc
    manifest = loaded.manifest
    if manifest.key != key or manifest.version != version:
        raise StrategyVerificationError("manifest identity does not match the draft")
    if manifest.content_hash != expected_hash:
        raise StrategyVerificationError("content hash does not match the draft")
