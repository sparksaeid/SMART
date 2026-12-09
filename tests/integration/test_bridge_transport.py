"""Private JSON-lines bridge transport and in-Wine server."""

from __future__ import annotations

import io
import json
import socket
import threading
import time
from collections import namedtuple
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from smart_brokers.errors import (
    AuthError,
    BrokerError,
    BrokerTimeout,
    Disconnected,
    UnknownSymbol,
)
from smart_brokers.mt5.bridge import BridgeServer, jsonable, serve, serve_socket
from smart_worker.terminals.bridge import BridgeMt5Client, SocketBridgeChannel

START = datetime(2026, 12, 7, 8, 34, tzinfo=UTC)
END = START + timedelta(hours=1)

Account = namedtuple(
    "Account",
    "login server currency balance equity margin margin_free leverage trade_allowed",
)
Position = namedtuple(
    "Position",
    "ticket time type volume price_open price_current sl tp profit symbol",
)
Deal = namedtuple(
    "Deal",
    "ticket position_id time type entry magic volume price commission swap profit symbol",
)
Symbol = namedtuple(
    "Symbol",
    "name digits point contract_size volume_min volume_max volume_step "
    "margin_initial currency_profit",
)
Tick = namedtuple("Tick", "time time_msc bid ask")

ACCOUNT = Account(12345678, "AronMarkets-Demo", "USD", 1000.0, 1000.0, 0.0, 1000.0, 100, True)
POSITION = Position(
    47572437, int(START.timestamp()), 0, 0.01, 1.08299, 1.08310, 0.0, 1.09, 0.11, "EURUSD."
)
DEAL = Deal(
    47572438,
    47572437,
    int(START.timestamp()),
    0,
    1,
    26_000,
    0.01,
    1.08310,
    -0.02,
    0.0,
    0.11,
    "EURUSD.",
)
SYMBOL = Symbol("EURUSD.", 5, 1e-05, 100000.0, 0.01, 10.0, 0.01, 1083.0, "USD")
TICK = Tick(int(START.timestamp()), int(START.timestamp() * 1000), 1.083, 1.08302)


class FakeMt5:
    def __init__(self, *, fail_initialize: bool = False) -> None:
        self.fail_initialize = fail_initialize
        self.initialized: dict[str, Any] | None = None
        self.history: tuple[datetime, datetime] | None = None
        self.selected: list[tuple[str, bool]] = []
        self.shutdown_called = False

    def initialize(self, **kwargs: Any) -> bool:
        self.initialized = kwargs
        if self.fail_initialize:
            raise RuntimeError(f"bad password {kwargs['password']}")
        return True

    def last_error(self) -> tuple[int, str]:
        return (0, "ok")

    def account_info(self) -> Account:
        return ACCOUNT

    def positions_get(self) -> tuple[Position, ...]:
        return (POSITION,)

    def history_deals_get(self, start: datetime, end: datetime) -> tuple[Deal, ...]:
        self.history = (start, end)
        return (DEAL,)

    def symbol_info(self, symbol: str) -> Symbol | None:
        return SYMBOL if symbol == "EURUSD." else None

    def symbol_info_tick(self, symbol: str) -> Tick | None:
        return TICK if symbol == "EURUSD." else None

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        self.selected.append((symbol, enable))
        return True

    def shutdown(self) -> None:
        self.shutdown_called = True


class FakeChannel:
    def __init__(self, server: BridgeServer) -> None:
        self.server = server
        self.payloads: list[dict[str, Any]] = []
        self.closed = False

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(payload)
        return self.server.handle(payload)

    def close(self) -> None:
        self.closed = True


class StubChannel:
    def __init__(self, error: dict[str, Any]) -> None:
        self.error = error

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {"id": payload["id"], "ok": False, "error": self.error}

    def close(self) -> None:
        pass


def init_request(request_id: int, password: str) -> dict[str, Any]:
    return {
        "id": request_id,
        "method": "initialize",
        "params": {
            "path": "/opt/smart/prefix",
            "login": 12345678,
            "password": password,
            "server": "AronMarkets-Demo",
            "timeout": 30_000,
            "portable": True,
        },
    }


def test_server_round_trip_serializes_vendor_records() -> None:
    mt5 = FakeMt5()
    server = BridgeServer(mt5)

    initialized = server.handle(init_request(1, "private-password"))
    assert initialized == {"id": 1, "ok": True, "result": True}
    assert mt5.initialized is not None
    assert mt5.initialized["password"] == "private-password"
    assert mt5.initialized["path"] == "/opt/smart/prefix"

    account = server.handle({"id": 2, "method": "account_info", "params": {}})
    assert account["result"]["login"] == 12345678
    assert account["result"]["server"] == "AronMarkets-Demo"

    positions = server.handle({"id": 3, "method": "positions_get", "params": {}})
    assert positions["result"][0]["symbol"] == "EURUSD."

    history = server.handle(
        {
            "id": 4,
            "method": "history_deals_get",
            "params": {"start": START.isoformat(), "end": END.isoformat()},
        }
    )
    assert history["result"][0]["ticket"] == 47572438
    assert mt5.history == (START, END)

    spec = server.handle({"id": 5, "method": "symbol_info", "params": {"symbol": "EURUSD."}})
    assert spec["result"]["digits"] == 5

    tick = server.handle({"id": 6, "method": "symbol_info_tick", "params": {"symbol": "EURUSD."}})
    assert tick["result"]["bid"] == 1.083

    selected = server.handle(
        {"id": 7, "method": "symbol_select", "params": {"symbol": "EURUSD.", "enable": True}}
    )
    assert selected["result"] is True
    assert mt5.selected == [("EURUSD.", True)]

    errors = server.handle({"id": 8, "method": "last_error", "params": {}})
    assert errors["result"] == [0, "ok"]

    stopped = server.handle({"id": 9, "method": "shutdown", "params": {}})
    assert stopped["result"] is None
    assert mt5.shutdown_called is True
    assert server.stopped is True


def test_server_scrubs_the_password_from_errors() -> None:
    server = BridgeServer(FakeMt5(fail_initialize=True))
    response = server.handle(init_request(1, "private-password"))

    assert response["ok"] is False
    assert response["error"]["type"] == "RuntimeError"
    assert "private-password" not in response["error"]["message"]
    assert "***" in response["error"]["message"]


def test_server_rejects_unknown_methods_and_bad_json() -> None:
    server = BridgeServer(FakeMt5())

    unknown = server.handle({"id": 1, "method": "nope", "params": {}})
    assert unknown["ok"] is False
    assert unknown["error"]["type"] == "BridgeProtocolError"

    bad = server.handle(None)
    assert bad["ok"] is False


def test_serve_reads_lines_and_stops_after_shutdown() -> None:
    reader = io.StringIO(
        json.dumps(init_request(1, "private-password"))
        + "\n"
        + json.dumps({"id": 2, "method": "shutdown"})
        + "\n"
    )
    writer = io.StringIO()
    serve(reader, writer, BridgeServer(FakeMt5()))

    responses = [json.loads(line) for line in writer.getvalue().splitlines()]
    assert [item["id"] for item in responses] == [1, 2]
    assert responses[1]["ok"] is True


def test_bridge_client_round_trip_over_a_channel() -> None:
    mt5 = FakeMt5()
    channel = FakeChannel(BridgeServer(mt5))
    client = BridgeMt5Client(channel)

    assert client.initialize(
        path="/opt/smart/prefix",
        login=12345678,
        password="private-password",
        server="AronMarkets-Demo",
        timeout=30_000,
        portable=True,
    )
    account = client.account_info()
    positions = client.positions_get()
    history = client.history_deals_get(START, END)
    spec = client.symbol_info("EURUSD.")
    tick = client.symbol_info_tick("EURUSD.")
    assert account is not None
    assert positions is not None
    assert history is not None
    assert spec is not None
    assert tick is not None
    assert account.login == 12345678
    assert positions[0].symbol == "EURUSD."
    assert history[0].ticket == 47572438
    assert spec.digits == 5
    assert tick.ask == 1.08302
    assert client.symbol_select("EURUSD.", True) is True
    assert client.last_error() == (0, "ok")
    client.shutdown()
    client.close()

    assert mt5.history == (START, END)
    assert channel.closed is True


def test_bridge_client_maps_typed_errors() -> None:
    auth = BridgeMt5Client(StubChannel({"type": "AuthError", "message": "bad login"}))
    with pytest.raises(AuthError):
        auth.account_info()

    unknown = BridgeMt5Client(
        StubChannel({"type": "UnknownSymbol", "message": "missing", "symbol": "XAUUSD"})
    )
    with pytest.raises(UnknownSymbol) as caught:
        unknown.symbol_info("XAUUSD")
    assert caught.value.symbol == "XAUUSD"


def test_bridge_client_rejects_a_mismatched_response_id() -> None:
    class WrongIdChannel:
        def request(self, payload: dict[str, Any]) -> dict[str, Any]:
            return {"id": payload["id"] + 1, "ok": True, "result": None}

        def close(self) -> None:
            pass

    with pytest.raises(BrokerError, match="id mismatch"):
        BridgeMt5Client(WrongIdChannel()).account_info()


def test_jsonable_serializes_numpy_like_arrays() -> None:
    class Array:
        def tolist(self) -> list[tuple[int, float]]:
            return [(1, 1.5), (2, 2.5)]

    class Record:
        def __init__(self, time: int, close: float) -> None:
            self.time = time
            self.close = close

        def __getitem__(self, name: str) -> int | float:
            return cast("int | float", getattr(self, name))

    class Structured:
        dtype = SimpleNamespace(names=("time", "close"))
        shape = (2,)

        def __iter__(self) -> Any:
            yield Record(1, 1.5)
            yield Record(2, 2.5)

    assert jsonable(Array()) == [[1, 1.5], [2, 2.5]]
    assert jsonable(Structured()) == [
        {"time": 1, "close": 1.5},
        {"time": 2, "close": 2.5},
    ]


def test_shared_server_keeps_the_terminal_after_a_client_shutdown() -> None:
    mt5 = FakeMt5()
    server = BridgeServer(mt5, shared=True)

    assert server.handle(init_request(1, "private-password"))["result"] is True
    stopped = server.handle({"id": 2, "method": "shutdown", "params": {}})
    assert stopped == {"id": 2, "ok": True, "result": None}
    assert mt5.shutdown_called is False
    assert server.stopped is False

    account = server.handle({"id": 3, "method": "account_info", "params": {}})
    assert account["result"]["login"] == 12345678


def test_socket_channel_reconnects_after_a_disconnect() -> None:
    listener = socket.create_server(("127.0.0.1", 0))
    host, port = listener.getsockname()

    def accept() -> None:
        first, _ = listener.accept()
        first.close()
        second, _ = listener.accept()
        with second:
            reader = second.makefile("r", encoding="utf-8")
            writer = second.makefile("w", encoding="utf-8")
            request = json.loads(reader.readline())
            writer.write(
                json.dumps({"id": request["id"], "ok": True, "result": request["id"]}) + "\n"
            )
            writer.flush()

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    channel = SocketBridgeChannel.lazy(host, port, timeout=2.0)
    with pytest.raises(Disconnected):
        channel.request({"id": 1, "method": "account_info", "params": {}})
    response = channel.request({"id": 2, "method": "account_info", "params": {}})
    channel.close()
    listener.close()
    thread.join(timeout=2)

    assert response["result"] == 2


def test_socket_server_serves_two_clients_concurrently() -> None:
    probe = socket.create_server(("127.0.0.1", 0))
    port = int(probe.getsockname()[1])
    probe.close()
    threading.Thread(
        target=serve_socket,
        args=("127.0.0.1", port, FakeMt5()),
        daemon=True,
    ).start()

    first = None
    for _ in range(50):
        try:
            first = SocketBridgeChannel.connect("127.0.0.1", port, timeout=1.0)
            break
        except OSError:
            time.sleep(0.05)
    assert first is not None

    second = SocketBridgeChannel.connect("127.0.0.1", port, timeout=1.0)
    first_client = BridgeMt5Client(first)
    second_client = BridgeMt5Client(second)
    assert first_client.initialize(
        path="/opt/smart/prefix",
        login=12345678,
        password="private-password",
        server="AronMarkets-Demo",
        timeout=30_000,
        portable=True,
    )
    second_account = second_client.account_info()
    first_account = first_client.account_info()
    assert second_account is not None
    assert first_account is not None
    assert second_account.login == 12345678
    assert first_account.login == 12345678
    first.close()
    second.close()


def test_socket_channel_round_trip() -> None:
    client_socket, server_socket = socket.socketpair()
    channel = SocketBridgeChannel(client_socket)

    def respond() -> None:
        with server_socket:
            reader = server_socket.makefile("r", encoding="utf-8")
            writer = server_socket.makefile("w", encoding="utf-8")
            request = json.loads(reader.readline())
            writer.write(
                json.dumps({"id": request["id"], "ok": True, "result": {"login": 1}}) + "\n"
            )
            writer.flush()

    thread = threading.Thread(target=respond)
    thread.start()
    response = channel.request({"id": 7, "method": "account_info", "params": {}})
    thread.join(timeout=2)
    channel.close()

    assert response["result"]["login"] == 1


def test_socket_channel_timeout_and_disconnect() -> None:
    client_socket, server_socket = socket.socketpair()
    client_socket.settimeout(0.05)
    channel = SocketBridgeChannel(client_socket)
    with pytest.raises(BrokerTimeout):
        channel.request({"id": 1, "method": "account_info", "params": {}})
    channel.close()
    server_socket.close()

    client_socket, server_socket = socket.socketpair()
    channel = SocketBridgeChannel(client_socket)
    server_socket.close()
    with pytest.raises(Disconnected):
        channel.request({"id": 1, "method": "account_info", "params": {}})
    channel.close()
