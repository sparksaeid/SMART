"""Structured JSON logging with a stable, grep-friendly event shape."""

from __future__ import annotations

import json
import logging
import sys
import threading
from collections.abc import Mapping, MutableMapping
from contextlib import suppress
from pathlib import Path
from typing import Any, cast

import structlog
from structlog.typing import FilteringBoundLogger, Processor

from smart_core.scrub import scrub_processor

_LEVELS = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}

_sink_path: Path | None = None
_sink_lock = threading.Lock()


def _file_sink(
    logger: Any,
    method_name: str,
    event_dict: MutableMapping[str, Any],
) -> Mapping[str, Any]:
    del logger, method_name
    path = _sink_path
    if path is not None:
        line = json.dumps(event_dict, default=str, ensure_ascii=False)
        with _sink_lock, path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    return event_dict


def configure_logging(
    level: str = "INFO",
    *,
    json_logs: bool = True,
    log_dir: Path | None = None,
) -> None:
    global _sink_path
    numeric_level = _LEVELS.get(level.upper())
    if numeric_level is None:
        raise ValueError(f"unknown log level: {level!r}")

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        _sink_path = log_dir / "smart.jsonl"
        _sink_path.touch(exist_ok=True)
        with suppress(OSError):
            _sink_path.chmod(0o600)
    else:
        _sink_path = None

    processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.format_exc_info,
        scrub_processor,
        _file_sink,
    ]
    processors.append(
        structlog.processors.JSONRenderer()
        if json_logs
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str) -> FilteringBoundLogger:
    return cast(FilteringBoundLogger, structlog.get_logger(name))
