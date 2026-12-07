"""Wine IPC patch is a no-op outside Windows and fails soft."""

from __future__ import annotations

import sys

import pytest
from smart_brokers.mt5.wine_patch import apply_ipc_patch


@pytest.mark.skipif(sys.platform == "win32", reason="native Windows has no Wine IPC deadlock")
def test_patch_is_a_noop_outside_windows() -> None:
    assert apply_ipc_patch() is False
