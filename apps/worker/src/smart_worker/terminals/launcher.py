"""Terminal process launchers; production uses subprocess, tests use fakes."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Protocol

from smart_worker.terminals.types import TerminalSpec


class TerminalProcess(Protocol):
    @property
    def pid(self) -> int: ...

    def poll(self) -> int | None: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...

    def wait(self, timeout: float | None = None) -> int | None: ...


class TerminalLauncher(Protocol):
    def start(self, spec: TerminalSpec) -> TerminalProcess: ...

    def stop(self, process: TerminalProcess, *, timeout: float) -> None: ...


@dataclass(frozen=True, slots=True)
class LaunchCommand:
    argv: tuple[str, ...]
    env: Mapping[str, str] = field(default_factory=dict)
    cwd: str | None = None


def wine_bridge_command(spec: TerminalSpec, *, python: str = "python") -> LaunchCommand:
    # shortcut: production command builders start Xvfb/MT5 around this bridge command.
    argv = ["wine", python, "-m", "smart_brokers.mt5.bridge"]
    if spec.namespace:
        argv = ["ip", "netns", "exec", spec.namespace, *argv]
    return LaunchCommand(
        argv=tuple(argv),
        env={
            "WINEPREFIX": spec.prefix_path,
            "WINEDEBUG": "-all",
            "SMART_BRIDGE_HOST": "127.0.0.1",
            "SMART_BRIDGE_PORT": str(spec.bridge_port),
        },
        cwd=spec.terminal_path or None,
    )


class _PopenProcess:
    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process

    @property
    def pid(self) -> int:
        return self._process.pid

    def poll(self) -> int | None:
        return self._process.poll()

    def terminate(self) -> None:
        self._process.terminate()

    def kill(self) -> None:
        self._process.kill()

    def wait(self, timeout: float | None = None) -> int | None:
        return self._process.wait(timeout=timeout)


class SubprocessLauncher:
    def __init__(
        self,
        command_builder: Callable[[TerminalSpec], LaunchCommand],
    ) -> None:
        self._command_builder = command_builder

    def start(self, spec: TerminalSpec) -> TerminalProcess:
        command = self._command_builder(spec)
        process = subprocess.Popen(  # noqa: S603 - argv is built here, never a shell
            command.argv,
            cwd=command.cwd,
            env={**os.environ, **command.env},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return _PopenProcess(process)

    def stop(self, process: TerminalProcess, *, timeout: float) -> None:
        with suppress(OSError):
            process.terminate()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=timeout)
