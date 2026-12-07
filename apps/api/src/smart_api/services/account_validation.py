"""One-shot supervisor-backed account validation."""

from __future__ import annotations

import socket
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from smart_brokers.mt5 import Mt5Credentials, Mt5MonitorGateway
from smart_brokers.types import BrokerAccountInfo
from smart_core.config import Settings
from smart_marketdata.symbols import SymbolRegistry
from smart_worker.terminals import (
    TerminalLauncher,
    TerminalSpec,
    TerminalSupervisor,
)
from smart_worker.terminals.bridge import BridgeMt5Client, SocketBridgeChannel


def free_port() -> int:
    # shortcut: the port is reserved then released; the terminal binds it immediately.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class SupervisorAccountValidator:
    """Starts an isolated terminal, logs in through the bridge, then stops it."""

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

    async def validate(
        self,
        *,
        login: int,
        password: str,
        server: str,
    ) -> BrokerAccountInfo:
        account_id = f"validate-{uuid4().hex}"
        port = self._port_provider()
        spec = TerminalSpec(
            account_id=account_id,
            login=login,
            server=server,
            prefix_path=str(self._prefix_root / account_id),
            bridge_port=port,
        )
        self._supervisor.start(spec)
        channel: SocketBridgeChannel | None = None
        gateway: Mt5MonitorGateway | None = None
        try:
            channel = SocketBridgeChannel.connect(self._host, port, timeout=self._timeout)
            gateway = Mt5MonitorGateway(
                BridgeMt5Client(channel),
                Mt5Credentials(login=login, password=password, server=server),
                symbols=self._symbols,
                broker_id=self._broker_id,
                timeout=self._timeout,
            )
            await gateway.connect()
            return await gateway.get_account()
        finally:
            if gateway is not None:
                await gateway.disconnect()
            if channel is not None:
                channel.close()
            self._supervisor.stop(account_id)


def supervisor_validator(
    settings: Settings,
    *,
    launcher: TerminalLauncher,
) -> SupervisorAccountValidator:
    supervisor = TerminalSupervisor(
        launcher,
        max_active=settings.max_active_terminals,
    )
    return SupervisorAccountValidator(
        supervisor,
        prefix_root=settings.terminal_prefix_root,
        symbols=SymbolRegistry.from_yaml(settings.brokers_config_path),
    )
