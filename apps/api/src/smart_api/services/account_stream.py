"""Account stream provider seam and the persistent supervisor-backed feed."""

from __future__ import annotations

import socket
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
from uuid import UUID

from smart_brokers.errors import BrokerError
from smart_brokers.mt5 import Mt5Credentials, Mt5MonitorGateway
from smart_brokers.types import BrokerAccountInfo, BrokerPosition
from smart_marketdata.symbols import SymbolRegistry
from smart_worker.terminals import TerminalSpec, TerminalSupervisor
from smart_worker.terminals.bridge import BridgeMt5Client, SocketBridgeChannel

from smart_api.schemas.account_stream import AccountUpdate, PositionUpdate


@dataclass(frozen=True, slots=True)
class StreamCredentials:
    login: int
    password: str = field(repr=False)
    server: str


class AccountStreamProvider(Protocol):
    async def read(
        self,
        account_id: UUID,
        credentials: StreamCredentials,
    ) -> AccountUpdate | None: ...


class UnavailableAccountStream:
    async def read(
        self,
        account_id: UUID,
        credentials: StreamCredentials,
    ) -> AccountUpdate | None:
        return None


def free_port() -> int:
    # shortcut: reserved then released; the terminal binds it immediately.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@dataclass(slots=True)
class _Session:
    spec: TerminalSpec
    channel: SocketBridgeChannel
    gateway: Mt5MonitorGateway


class SupervisorAccountStream:
    """Keeps one terminal/gateway per account and maps it to stream payloads."""

    def __init__(
        self,
        supervisor: TerminalSupervisor,
        *,
        prefix_root: Path,
        symbols: SymbolRegistry,
        host: str = "127.0.0.1",
        timeout: float = 30.0,
        port_provider: Callable[[], int] = free_port,
        broker_id: str = "aron",
    ) -> None:
        self._supervisor = supervisor
        self._prefix_root = prefix_root
        self._symbols = symbols
        self._host = host
        self._timeout = timeout
        self._port_provider = port_provider
        self._broker_id = broker_id
        self._sessions: dict[UUID, _Session] = {}

    async def _ensure(self, account_id: UUID, credentials: StreamCredentials) -> Mt5MonitorGateway:
        existing = self._sessions.get(account_id)
        if existing is not None:
            return existing.gateway
        port = self._port_provider()
        spec = TerminalSpec(
            account_id=f"account-{account_id}",
            login=credentials.login,
            server=credentials.server,
            prefix_path=str(self._prefix_root / str(account_id)),
            bridge_port=port,
        )
        self._supervisor.start(spec)
        channel: SocketBridgeChannel | None = None
        try:
            channel = SocketBridgeChannel.connect(self._host, port, timeout=self._timeout)
            gateway = Mt5MonitorGateway(
                BridgeMt5Client(channel),
                Mt5Credentials(
                    login=credentials.login,
                    password=credentials.password,
                    server=credentials.server,
                ),
                symbols=self._symbols,
                broker_id=self._broker_id,
                timeout=self._timeout,
            )
            await gateway.connect()
        except Exception:
            if channel is not None:
                channel.close()
            self._supervisor.stop(spec.account_id)
            raise
        self._sessions[account_id] = _Session(spec=spec, channel=channel, gateway=gateway)
        return gateway

    async def _drop(self, account_id: UUID) -> None:
        session = self._sessions.pop(account_id, None)
        if session is None:
            return
        with suppress(BrokerError):
            await session.gateway.disconnect()
        session.channel.close()
        self._supervisor.stop(session.spec.account_id)

    async def read(
        self,
        account_id: UUID,
        credentials: StreamCredentials,
    ) -> AccountUpdate | None:
        gateway = await self._ensure(account_id, credentials)
        try:
            info = await gateway.get_account()
            positions = await gateway.get_positions()
        except BrokerError:
            await self._drop(account_id)
            raise
        return _update(info, positions)

    def stop(self, account_id: str) -> None:
        try:
            parsed = UUID(account_id)
        except ValueError:
            return
        session = self._sessions.pop(parsed, None)
        if session is None:
            return
        session.channel.close()
        self._supervisor.stop(session.spec.account_id)

    def close_all(self) -> None:
        for account_id in tuple(self._sessions):
            self.stop(str(account_id))


def _update(info: BrokerAccountInfo, positions: list[BrokerPosition]) -> AccountUpdate:
    return AccountUpdate(
        balance=info.balance,
        equity=info.equity,
        margin_used=info.margin_used,
        free_margin=info.free_margin,
        floating_pnl=info.equity - info.balance,
        currency=info.currency,
        leverage=info.leverage,
        trade_allowed=info.trade_allowed,
        positions=[
            PositionUpdate(
                position_id=position.position_id,
                symbol=position.symbol,
                side=position.side.value,
                volume=position.volume,
                open_price=position.open_price,
                current_price=position.current_price,
                stop_loss=position.stop_loss,
                take_profit=position.take_profit,
                floating_pnl=position.floating_pnl,
                opened_at=position.opened_at,
            )
            for position in positions
        ],
        as_of=info.as_of,
    )
