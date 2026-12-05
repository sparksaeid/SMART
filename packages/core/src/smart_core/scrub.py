"""Scrub secrets from logs and audit payloads."""

from __future__ import annotations

import re
from collections.abc import MutableMapping
from typing import Any, cast

from pydantic import SecretStr

REDACTED = "[REDACTED]"

_SENSITIVE_KEYS = {
    "access_token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
    "credential_master_key",
    "hash",
    "init_data",
    "initdata",
    "jwt",
    "password",
    "refresh_token",
    "passwd",
    "private_key",
    "secret",
    "token",
}
_SENSITIVE_SUFFIXES = (
    "_api_key",
    "_credential",
    "_master_key",
    "_password",
    "_private_key",
    "_secret",
    "_token",
)

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN[^-]*PRIVATE KEY-----.*?-----END[^-]*PRIVATE KEY-----",
            re.DOTALL,
        ),
        "[REDACTED PRIVATE KEY]",
    ),
    (
        re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{25,}\b"),
        "[REDACTED TELEGRAM TOKEN]",
    ),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED JWT]",
    ),
    (
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}"),
        "Bearer [REDACTED]",
    ),
    (
        re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
        "[REDACTED API KEY]",
    ),
    (
        re.compile(
            r"(?i)([\"']?(?:hash|password|passwd|secret|token|api[_-]?key|apikey|jwt|"
            r"init[_-]?data|credential[_-]?master[_-]?key)[\"']?\s*[:=]\s*)"
            r"[\"']?[^\"'\s,;&]+[\"']?"
        ),
        r"\1[REDACTED]",
    ),
)


def _normalized_key(key: str) -> str:
    return key.lower().replace("-", "_")


def is_sensitive_key(key: str) -> bool:
    normalized = _normalized_key(key)
    return normalized in _SENSITIVE_KEYS or normalized.endswith(_SENSITIVE_SUFFIXES)


def redact_text(value: str) -> str:
    scrubbed = value
    for pattern, replacement in _PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


def redact_value(value: Any, *, key: str | None = None) -> Any:
    if key is not None and is_sensitive_key(key):
        return REDACTED
    if isinstance(value, SecretStr):
        return REDACTED
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, bytes):
        return "[REDACTED BINARY]"
    if isinstance(value, dict):
        return {item_key: redact_value(item, key=str(item_key)) for item_key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


def scrub_processor(
    _logger: object,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    return cast(MutableMapping[str, Any], redact_value(dict(event_dict)))
