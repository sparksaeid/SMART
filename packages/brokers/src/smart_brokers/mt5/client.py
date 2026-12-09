"""MetaTrader5 bridge client protocol and in-process module adapter."""

from __future__ import annotations

import importlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol, cast

from smart_brokers.errors import AuthError, BrokerError, BrokerTimeout, Disconnected


@dataclass(frozen=True, slots=True)
class Mt5Credentials:
    login: int
    password: str = field(repr=False)
    server: str
    terminal_path: str = ""
    portable: bool = True
    timeout_ms: int = 30_000

    def __post_init__(self) -> None:
        if isinstance(self.login, bool) or not isinstance(self.login, int) or self.login <= 0:
            raise ValueError("login must be a positive integer")
        if not self.password:
            raise ValueError("password is required")
        if not self.server.strip():
            raise ValueError("server is required")
        if self.timeout_ms <= 0:
            raise ValueError("timeout_ms must be positive")


class Mt5Client(Protocol):
    """The subset of the vendor module the read-only gateway needs."""

    def initialize(
        self,
        *,
        path: str,
        login: int,
        password: str,
        server: str,
        timeout: int,
        portable: bool,
    ) -> bool: ...

    def last_error(self) -> tuple[int, str]: ...

    def account_info(self) -> Any | None: ...

    def positions_get(self) -> Sequence[Any] | None: ...

    def history_deals_get(self, start: datetime, end: datetime) -> Sequence[Any] | None: ...

    def copy_rates_range(
        self, symbol: str, timeframe: int, start: datetime, end: datetime
    ) -> Sequence[Any] | None: ...

    def symbol_info(self, symbol: str) -> Any | None: ...

    def symbol_info_tick(self, symbol: str) -> Any | None: ...

    def symbol_select(self, symbol: str, enable: bool) -> bool: ...

    def shutdown(self) -> None: ...


class Mt5ModuleClient:
    """Thin adapter over the vendor module; must run inside the Wine bridge."""

    def __init__(self, module: Any) -> None:
        self._mt5 = module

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
            self._mt5.initialize(
                path=path or None,
                login=login,
                password=password,
                server=server,
                timeout=timeout,
                portable=portable,
            )
        )

    def last_error(self) -> tuple[int, str]:
        code, message = self._mt5.last_error()
        return int(code), str(message)

    def account_info(self) -> Any | None:
        return self._mt5.account_info()

    def positions_get(self) -> Sequence[Any] | None:
        return cast("Sequence[Any] | None", self._mt5.positions_get())

    def history_deals_get(self, start: datetime, end: datetime) -> Sequence[Any] | None:
        return cast("Sequence[Any] | None", self._mt5.history_deals_get(start, end))

    def copy_rates_range(
        self, symbol: str, timeframe: int, start: datetime, end: datetime
    ) -> Sequence[Any] | None:
        return cast(
            "Sequence[Any] | None",
            self._mt5.copy_rates_range(symbol, timeframe, start, end),
        )

    def symbol_info(self, symbol: str) -> Any | None:
        return self._mt5.symbol_info(symbol)

    def symbol_info_tick(self, symbol: str) -> Any | None:
        return self._mt5.symbol_info_tick(symbol)

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        return bool(self._mt5.symbol_select(symbol, enable))

    def shutdown(self) -> None:
        self._mt5.shutdown()


def load_mt5_client() -> Mt5ModuleClient:
    # shortcut: in-process client; the private Wine RPC transport lands with T-006-06.
    try:
        module = importlib.import_module("MetaTrader5")
    except ModuleNotFoundError as exc:
        raise BrokerError(
            "MetaTrader5 is unavailable; run this adapter inside the Wine bridge"
        ) from exc
    return Mt5ModuleClient(module)


def init_error(code: int, message: str) -> BrokerError:
    detail = f"MT5 initialize failed ({code}): {message}"
    if code in {-6, -10007}:
        return AuthError(detail)
    if code in {-10004, -10005}:
        return BrokerTimeout(detail)
    if code in {-10002, -10031}:
        return Disconnected(detail)
    return BrokerError(detail)
