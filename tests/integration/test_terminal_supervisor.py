"""Terminal supervisor capacity, restart, idle-stop and launcher behavior."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta

import pytest
from smart_brokers.errors import BrokerError, CapacityError
from smart_worker.terminals import (
    LaunchCommand,
    SubprocessLauncher,
    TerminalProcess,
    TerminalSpec,
    TerminalState,
    TerminalSupervisor,
    wine_bridge_command,
)

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


class FakeProcess:
    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.exit_code: int | None = None
        self.terminated = False
        self.killed = False

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        self.exit_code = 0

    def kill(self) -> None:
        self.killed = True
        self.exit_code = -9

    def wait(self, timeout: float | None = None) -> int | None:
        return self.exit_code

    def crash(self, code: int = 1) -> None:
        self.exit_code = code


class FakeLauncher:
    def __init__(self) -> None:
        self.processes: list[FakeProcess] = []
        self.started: list[TerminalSpec] = []
        self.stopped: list[TerminalProcess] = []
        self.fail_next = False

    def start(self, spec: TerminalSpec) -> FakeProcess:
        if self.fail_next:
            self.fail_next = False
            raise OSError("wine failed")
        process = FakeProcess(1000 + len(self.processes))
        self.processes.append(process)
        self.started.append(spec)
        return process

    def stop(self, process: TerminalProcess, *, timeout: float) -> None:
        self.stopped.append(process)
        process.terminate()


def spec(account_id: str) -> TerminalSpec:
    return TerminalSpec(
        account_id=account_id,
        login=12345678,
        server="AronMarkets-Demo",
        prefix_path=f"/opt/smart/prefix/{account_id}",
        bridge_port=23001,
    )


def supervisor(launcher: FakeLauncher, clock: Clock, *, max_active: int = 2) -> TerminalSupervisor:
    return TerminalSupervisor(
        launcher,
        max_active=max_active,
        clock=clock,
        idle_timeout=timedelta(minutes=30),
        restart_base=timedelta(seconds=5),
        restart_max=timedelta(minutes=5),
    )


def test_start_is_idempotent_and_capacity_is_enforced() -> None:
    launcher = FakeLauncher()
    clock = Clock()
    pool = supervisor(launcher, clock)

    first = pool.start(spec("a"))
    assert first.state is TerminalState.RUNNING
    assert first.pid == 1000

    again = pool.start(spec("a"))
    assert again.pid == 1000
    assert len(launcher.started) == 1

    pool.start(spec("b"))
    with pytest.raises(CapacityError, match="capacity is full"):
        pool.start(spec("c"))

    utilization = pool.snapshot()
    assert utilization.active == 2
    assert utilization.available == 0
    assert [item.account_id for item in utilization.terminals] == ["a", "b"]

    assert pool.stop("a") is True
    assert pool.stop("a") is False
    assert launcher.processes[0].terminated is True

    pool.start(spec("c"))
    assert pool.snapshot().active == 2


def test_crash_restarts_with_exponential_backoff() -> None:
    launcher = FakeLauncher()
    clock = Clock()
    pool = supervisor(launcher, clock)
    pool.start(spec("a"))

    launcher.processes[0].crash()
    status = pool.health_check("a")
    assert status is not None
    assert status.state is TerminalState.RUNNING
    assert status.restarts == 1
    assert len(launcher.started) == 2
    assert status.next_restart_at == START + timedelta(seconds=5)

    launcher.processes[1].crash()
    clock.advance(seconds=1)
    status = pool.health_check("a")
    assert status is not None
    assert status.state is TerminalState.ERROR
    assert status.restarts == 1
    assert len(launcher.started) == 2
    assert status.last_error is not None
    assert "code 1" in status.last_error

    clock.advance(seconds=4)
    status = pool.health_check("a")
    assert status is not None
    assert status.state is TerminalState.RUNNING
    assert status.restarts == 2
    assert len(launcher.started) == 3
    assert status.next_restart_at == clock.now + timedelta(seconds=10)


def test_restart_failure_is_reported_and_retried() -> None:
    launcher = FakeLauncher()
    clock = Clock()
    pool = supervisor(launcher, clock)
    pool.start(spec("a"))
    launcher.processes[0].crash()
    launcher.fail_next = True

    status = pool.health_check("a")
    assert status is not None
    assert status.state is TerminalState.ERROR
    assert status.restarts == 1
    assert status.last_error is not None
    assert "restart failed" in status.last_error
    assert len(launcher.started) == 1

    clock.advance(seconds=5)
    status = pool.health_check("a")
    assert status is not None
    assert status.state is TerminalState.RUNNING
    assert status.restarts == 2
    assert len(launcher.started) == 2


def test_idle_stop_and_touch() -> None:
    launcher = FakeLauncher()
    clock = Clock()
    pool = supervisor(launcher, clock)

    pool.start(spec("a"))
    clock.advance(minutes=31)
    assert pool.stop_idle() == ("a",)
    assert launcher.processes[0].terminated is True
    assert pool.snapshot().active == 0

    pool.start(spec("b"))
    clock.advance(minutes=29)
    pool.touch("b")
    clock.advance(minutes=2)
    assert pool.stop_idle() == ()
    clock.advance(minutes=28)
    assert pool.stop_idle() == ("b",)


def test_start_failure_does_not_consume_capacity() -> None:
    launcher = FakeLauncher()
    clock = Clock()
    pool = supervisor(launcher, clock)
    launcher.fail_next = True

    with pytest.raises(BrokerError, match="failed to start"):
        pool.start(spec("a"))
    assert pool.snapshot().active == 0

    pool.start(spec("b"))
    assert pool.snapshot().active == 1


def test_health_check_unknown_and_shutdown() -> None:
    launcher = FakeLauncher()
    pool = supervisor(launcher, Clock())

    assert pool.health_check("missing") is None
    pool.start(spec("a"))
    pool.shutdown()
    assert pool.snapshot().active == 0
    assert launcher.processes[0].terminated is True


def test_wine_bridge_command_uses_the_prefix_namespace_and_port() -> None:
    value = TerminalSpec(
        account_id="a",
        login=12345678,
        server="AronMarkets-Demo",
        prefix_path="/opt/smart/prefix/a",
        bridge_port=23001,
        terminal_path="/opt/smart/terminal",
        namespace="smart-a",
    )
    command = wine_bridge_command(value)

    assert command.argv[:4] == ("ip", "netns", "exec", "smart-a")
    assert "wine" in command.argv
    assert command.env["WINEPREFIX"] == "/opt/smart/prefix/a"
    assert command.env["SMART_BRIDGE_PORT"] == "23001"
    assert command.cwd == "/opt/smart/terminal"


def test_subprocess_launcher_starts_and_stops_a_process() -> None:
    launcher = SubprocessLauncher(
        lambda _spec: LaunchCommand(argv=(sys.executable, "-c", "import time; time.sleep(0.2)"))
    )
    process = launcher.start(spec("a"))
    assert process.pid > 0
    launcher.stop(process, timeout=5)
    assert process.poll() is not None
