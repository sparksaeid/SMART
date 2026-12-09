"""Private bridge channel and Mt5Client implementation for the Linux worker."""

from __future__ import annotations

import json
import socket
import threading
from contextlib import suppress
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Protocol, TextIO, cast

from smart_brokers.errors import (
    AuthError,
    BrokerError,
    BrokerTimeout,
    CapacityError,
    Disconnected,
    InvalidRequest,
    PositionNotFound,
    ReadOnlyViolation,
    UnknownSymbol,
)
from smart_brokers.mt5.client import Mt5Client

_ERROR_TYPES: dict[str, type[BrokerError]] = {
    "AuthError": AuthError,
    "BrokerTimeout": BrokerTimeout,
    "CapacityError": CapacityError,
    "Disconnected": Disconnected,
    "InvalidRequest": InvalidRequest,
    "ReadOnlyViolation": ReadOnlyViolation,
}


class BridgeChannel(Protocol):
    def request(self, payload: dict[str, Any]) -> dict[str, Any]: ...

    def close(self) -> None: ...


def _error(payload: Any) -> BrokerError:
    if not isinstance(payload, dict):
        return BrokerError("bridge error")
    name = str(payload.get("type", "BrokerError"))
    message = str(payload.get("message", "bridge error"))
    if name == "UnknownSymbol":
        return UnknownSymbol(str(payload.get("symbol", message)))
    if name == "PositionNotFound":
        return PositionNotFound(str(payload.get("position_id", message)))
    return _ERROR_TYPES.get(name, BrokerError)(message)


def _namespace(value: Any) -> Any:
    if isinstance(value, dict):
        return SimpleNamespace(**{key: _namespace(item) for key, item in value.items()})
    if isinstance(value, list):
        return [_namespace(item) for item in value]
    return value


class SocketBridgeChannel:
    """JSON-lines channel over a TCP socket inside the terminal network namespace."""

    def __init__(
        self,
        connection: socket.socket | None = None,
        *,
        host: str = "",
        port: int = 0,
        timeout: float = 10.0,
    ) -> None:
        self._host = host
        self._port = port
        self._timeout = timeout
        self._socket: socket.socket | None = None
        self._reader: TextIO | None = None
        self._writer: TextIO | None = None
        self._lock = threading.Lock()
        if connection is not None:
            self._adopt(connection, apply_timeout=False)

    @classmethod
    def connect(cls, host: str, port: int, *, timeout: float = 10.0) -> SocketBridgeChannel:
        channel = cls(host=host, port=port, timeout=timeout)
        with channel._lock:
            channel._open()
        return channel

    @classmethod
    def lazy(cls, host: str, port: int, *, timeout: float = 10.0) -> SocketBridgeChannel:
        return cls(host=host, port=port, timeout=timeout)

    def _adopt(self, connection: socket.socket, *, apply_timeout: bool = True) -> None:
        if apply_timeout:
            connection.settimeout(self._timeout)
        self._socket = connection
        self._reader = connection.makefile("r", encoding="utf-8", newline="\n")
        self._writer = connection.makefile("w", encoding="utf-8", newline="\n")

    def _open(self) -> None:
        self._adopt(socket.create_connection((self._host, self._port), timeout=self._timeout))

    def _close_locked(self) -> None:
        for stream in (self._reader, self._writer):
            if stream is not None:
                with suppress(OSError):
                    stream.close()
        if self._socket is not None:
            with suppress(OSError):
                self._socket.close()
        self._socket = None
        self._reader = None
        self._writer = None

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self._socket is None:
                try:
                    self._open()
                except OSError as exc:
                    raise Disconnected(f"bridge connection failed: {exc}") from exc
            try:
                assert self._writer is not None
                assert self._reader is not None
                self._writer.write(json.dumps(payload, separators=(",", ":")) + "\n")
                self._writer.flush()
                line = self._reader.readline()
            except TimeoutError as exc:
                self._close_locked()
                raise BrokerTimeout("bridge request timed out") from exc
            except OSError as exc:
                self._close_locked()
                raise Disconnected(f"bridge connection failed: {exc}") from exc
            if not line:
                self._close_locked()
                raise Disconnected("bridge closed the connection")
            try:
                response = json.loads(line)
            except json.JSONDecodeError as exc:
                raise BrokerError("invalid bridge response") from exc
            if not isinstance(response, dict):
                raise BrokerError("invalid bridge response")
            return response

    def close(self) -> None:
        with self._lock:
            self._close_locked()


class BridgeMt5Client(Mt5Client):
    """Mt5Client implementation that forwards calls to the in-Wine bridge."""

    def __init__(self, channel: BridgeChannel) -> None:
        self._channel = channel
        self._next_id = 1

    def _call(self, method: str, **params: Any) -> Any:
        request_id = self._next_id
        self._next_id += 1
        response = self._channel.request({"id": request_id, "method": method, "params": params})
        if response.get("id") != request_id:
            raise BrokerError("bridge response id mismatch")
        if not response.get("ok"):
            raise _error(response.get("error"))
        return _namespace(response.get("result"))

    def initialize(
        self,
        *,
        path: str,
        login: int,
        password: str,
        server: str,
        timeout: int,
        portable: bool,
    ) -> bool:
        return bool(
            self._call(
                "initialize",
                path=path,
                login=login,
                password=password,
                server=server,
                timeout=timeout,
                portable=portable,
            )
        )

    def last_error(self) -> tuple[int, str]:
        result = self._call("last_error")
        return int(result[0]), str(result[1])

    def account_info(self) -> Any | None:
        return self._call("account_info")

    def positions_get(self) -> list[Any] | None:
        return cast("list[Any] | None", self._call("positions_get"))

    def history_deals_get(self, start: datetime, end: datetime) -> list[Any] | None:
        return cast(
            "list[Any] | None",
            self._call("history_deals_get", start=start.isoformat(), end=end.isoformat()),
        )

    def copy_rates_range(
        self, symbol: str, timeframe: int, start: datetime, end: datetime
    ) -> list[Any] | None:
        return cast(
            "list[Any] | None",
            self._call(
                "copy_rates_range",
                symbol=symbol,
                timeframe=timeframe,
                start=start.isoformat(),
                end=end.isoformat(),
            ),
        )

    def symbol_info(self, symbol: str) -> Any | None:
        return self._call("symbol_info", symbol=symbol)

    def symbol_info_tick(self, symbol: str) -> Any | None:
        return self._call("symbol_info_tick", symbol=symbol)

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        return bool(self._call("symbol_select", symbol=symbol, enable=enable))

    def shutdown(self) -> None:
        self._call("shutdown")

    def close(self) -> None:
        self._channel.close()
