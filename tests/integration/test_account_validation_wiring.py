"""Supervisor-backed validation: start bridge, login, read, stop."""

from __future__ import annotations

import asyncio
import socket
import threading
from collections import namedtuple
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from smart_api.services.account_validation import SupervisorAccountValidator
from smart_brokers.errors import AuthError
from smart_brokers.mt5.bridge import BridgeServer, serve
from smart_marketdata.symbols import SymbolRegistry
from smart_worker.terminals import TerminalProcess, TerminalSpec, TerminalSupervisor

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
Account = namedtuple(
    "Account",
    "login server currency balance equity margin margin_free leverage trade_allowed",
)


class FakeMt5:
    def __init__(self, *, authorize: bool = True) -> None:
        self.authorize = authorize
        self.initialized: dict[str, Any] | None = None
        self.shutdown_called = False

    def initialize(self, **kwargs: Any) -> bool:
        self.initialized = kwargs
        return self.authorize

    def last_error(self) -> tuple[int, str]:
        return (0, "ok") if self.authorize else (-6, "Authorization failed")

    def account_info(self) -> Account:
        return Account(
            login=12345678,
            server="AronMarkets-Demo",
            currency="USD",
            balance=1000.0,
            equity=1001.5,
            margin=0.0,
            margin_free=1001.5,
            leverage=100,
            trade_allowed=False,
        )

    def shutdown(self) -> None:
        self.shutdown_called = True


class FakeProcess:
    def __init__(self) -> None:
        self.pid = 4242
        self.exit_code: int | None = None
        self.terminated = False

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        self.exit_code = 0

    def kill(self) -> None:
        self.exit_code = -9

    def wait(self, timeout: float | None = None) -> int | None:
        return self.exit_code


class FakeLauncher:
    def __init__(self, mt5: FakeMt5) -> None:
        self.server = BridgeServer(mt5)
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port = int(self.listener.getsockname()[1])
        self.process = FakeProcess()
        self.thread: threading.Thread | None = None

    def start(self, spec: TerminalSpec) -> FakeProcess:
        assert spec.bridge_port == self.port
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self.process

    def _serve(self) -> None:
        while not self.server.stopped:
            try:
                connection, _ = self.listener.accept()
            except OSError:
                break
            with connection:
                reader = connection.makefile("r", encoding="utf-8")
                writer = connection.makefile("w", encoding="utf-8")
                serve(reader, writer, self.server)

    def stop(self, process: TerminalProcess, *, timeout: float) -> None:
        self.listener.close()
        process.terminate()
        if self.thread is not None:
            self.thread.join(timeout=2)


def registry() -> SymbolRegistry:
    return SymbolRegistry.from_yaml(Path("brokers.yaml"))


def test_validator_starts_the_bridge_reads_the_account_and_stops() -> None:
    mt5 = FakeMt5()
    launcher = FakeLauncher(mt5)
    supervisor = TerminalSupervisor(launcher, max_active=1)
    validator = SupervisorAccountValidator(
        supervisor,
        prefix_root=Path("prefixes"),
        symbols=registry(),
        port_provider=lambda: launcher.port,
    )

    info = asyncio.run(
        validator.validate(
            login=12345678,
            password="investor-secret",
            server="AronMarkets-Demo",
        )
    )

    assert info.login == 12345678
    assert info.balance == Decimal("1000.0")
    assert info.leverage == 100
    assert mt5.initialized is not None
    assert mt5.initialized["password"] == "investor-secret"
    assert mt5.shutdown_called is True
    assert supervisor.snapshot().active == 0
    assert launcher.process.terminated is True
    assert registry().to_broker("aron", "EURUSD") == "EURUSD."


def test_validator_stops_the_terminal_after_an_auth_failure() -> None:
    mt5 = FakeMt5(authorize=False)
    launcher = FakeLauncher(mt5)
    supervisor = TerminalSupervisor(launcher, max_active=1)
    validator = SupervisorAccountValidator(
        supervisor,
        prefix_root=Path("prefixes"),
        symbols=registry(),
        port_provider=lambda: launcher.port,
    )

    with pytest.raises(AuthError):
        asyncio.run(
            validator.validate(
                login=12345678,
                password="wrong",
                server="AronMarkets-Demo",
            )
        )

    assert supervisor.snapshot().active == 0
    assert launcher.process.terminated is True
