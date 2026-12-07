"""Persistent supervisor-backed account stream: positions, cleanup and failure."""

from __future__ import annotations

import asyncio
import socket
import threading
from collections import namedtuple
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from smart_api.services.account_stream import StreamCredentials, SupervisorAccountStream
from smart_brokers.errors import Disconnected
from smart_brokers.mt5.bridge import BridgeServer, serve
from smart_marketdata.symbols import SymbolRegistry
from smart_worker.terminals import TerminalProcess, TerminalSpec, TerminalSupervisor

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
Account = namedtuple(
    "Account",
    "login server currency balance equity margin margin_free leverage trade_allowed",
)
Position = namedtuple(
    "Position",
    "ticket time type volume price_open price_current sl tp profit symbol",
)


class FakeMt5:
    def __init__(self) -> None:
        self.fail_account = False
        self.shutdown_called = False

    def initialize(self, **kwargs: Any) -> bool:
        return True

    def last_error(self) -> tuple[int, str]:
        return (0, "ok")

    def account_info(self) -> Account:
        if self.fail_account:
            raise Disconnected("terminal dropped")
        return Account(
            login=12345678,
            server="AronMarkets-Demo",
            currency="USD",
            balance=1000.0,
            equity=1001.5,
            margin=100.0,
            margin_free=901.5,
            leverage=100,
            trade_allowed=False,
        )

    def positions_get(self) -> tuple[Position, ...]:
        return (
            Position(
                47572437,
                int(START.timestamp()),
                0,
                0.01,
                1.08299,
                1.08310,
                0.0,
                1.09,
                0.11,
                "EURUSD.",
            ),
        )

    def history_deals_get(self, start: datetime, end: datetime) -> None:
        return None

    def symbol_info(self, symbol: str) -> None:
        return None

    def symbol_info_tick(self, symbol: str) -> None:
        return None

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        return False

    def shutdown(self) -> None:
        self.shutdown_called = True


class FakeProcess:
    def __init__(self) -> None:
        self.pid = 5252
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


def credentials() -> StreamCredentials:
    return StreamCredentials(
        login=12345678,
        password="investor-secret",
        server="AronMarkets-Demo",
    )


def test_stream_maps_positions_and_stops_the_terminal() -> None:
    mt5 = FakeMt5()
    launcher = FakeLauncher(mt5)
    supervisor = TerminalSupervisor(launcher, max_active=1)
    stream = SupervisorAccountStream(
        supervisor,
        prefix_root=Path("prefixes"),
        symbols=registry(),
        port_provider=lambda: launcher.port,
    )
    account_id = uuid4()

    update = asyncio.run(stream.read(account_id, credentials()))

    assert update is not None
    assert update.balance == Decimal("1000.0")
    assert update.equity == Decimal("1001.5")
    assert update.floating_pnl == Decimal("1.5")
    assert update.positions[0].symbol == "EURUSD"
    assert update.positions[0].floating_pnl == Decimal("0.11")
    assert supervisor.snapshot().active == 1

    stream.stop(str(account_id))
    assert supervisor.snapshot().active == 0
    assert launcher.process.terminated is True


def test_stream_drops_the_terminal_when_the_bridge_disconnects() -> None:
    mt5 = FakeMt5()
    launcher = FakeLauncher(mt5)
    supervisor = TerminalSupervisor(launcher, max_active=1)
    stream = SupervisorAccountStream(
        supervisor,
        prefix_root=Path("prefixes"),
        symbols=registry(),
        port_provider=lambda: launcher.port,
    )
    account_id = uuid4()
    assert asyncio.run(stream.read(account_id, credentials())) is not None

    mt5.fail_account = True
    with pytest.raises(Disconnected):
        asyncio.run(stream.read(account_id, credentials()))

    assert supervisor.snapshot().active == 0
    assert launcher.process.terminated is True


def test_stop_ignores_unknown_or_non_uuid_ids() -> None:
    mt5 = FakeMt5()
    launcher = FakeLauncher(mt5)
    supervisor = TerminalSupervisor(launcher, max_active=1)
    stream = SupervisorAccountStream(
        supervisor,
        prefix_root=Path("prefixes"),
        symbols=registry(),
        port_provider=lambda: launcher.port,
    )

    stream.stop("not-a-uuid")
    stream.stop(str(uuid4()))
    assert supervisor.snapshot().active == 0
