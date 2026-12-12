"""Smoke-test that every workspace package is installed and importable."""

from __future__ import annotations

import importlib

import pytest
from smart_core import __version__

PACKAGES = [
    "smart_api",
    "smart_bot",
    "smart_worker",
    "smart_core",
    "smart_engine",
    "smart_strategy_sdk",
    "smart_strategies",
    "smart_brokers",
    "smart_marketdata",
    "smart_news",
    "smart_risk",
]


@pytest.mark.parametrize("package", PACKAGES)
def test_package_imports(package: str) -> None:
    module = importlib.import_module(package)
    assert module.__version__ == __version__
