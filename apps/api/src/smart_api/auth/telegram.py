"""Verify Telegram Mini App initData without trusting any client-supplied identity."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

_MAX_FUTURE_SKEW_SECONDS = 60


class InitDataError(Exception):
    """A safe, typed initData failure; never include the payload in the message."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class TelegramUser:
    id: int
    username: str | None
    language: str


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def _data_check_string(
    items: list[tuple[str, str]],
    *,
    exclude_signature: bool = False,
) -> str:
    return "\n".join(
        f"{key}={value}"
        for key, value in sorted(items)
        if key != "hash" and (not exclude_signature or key != "signature")
    )


def verify_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = 86_400,
    *,
    now: int | None = None,
) -> TelegramUser:
    if not init_data or not bot_token:
        raise InitDataError("malformed")

    try:
        items = parse_qsl(init_data, keep_blank_values=True)
    except ValueError as exc:
        raise InitDataError("malformed") from exc

    values = dict(items)
    received_hash = values.get("hash")
    if not received_hash:
        raise InitDataError("missing_hash")

    check_string = _data_check_string(items)
    secret = _secret_key(bot_token)
    computed_hash = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed_hash, received_hash):
        # Recent Telegram clients add an Ed25519 `signature` field. Some clients compute the
        # bot-token HMAC without that field; accept it as long as the rest of the payload matches.
        if any(key == "signature" for key, _ in items):
            fallback = _data_check_string(items, exclude_signature=True)
            computed_hash = hmac.new(secret, fallback.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(computed_hash, received_hash):
            raise InitDataError("invalid_hash")

    try:
        auth_date = int(values["auth_date"])
    except (KeyError, ValueError) as exc:
        raise InitDataError("missing_auth_date") from exc

    current = int(time.time()) if now is None else now
    if auth_date > current + _MAX_FUTURE_SKEW_SECONDS:
        raise InitDataError("future_auth_date")
    if current - auth_date > max_age_seconds:
        raise InitDataError("expired")

    raw_user = values.get("user")
    if not raw_user:
        raise InitDataError("missing_user")
    try:
        user = json.loads(raw_user)
    except json.JSONDecodeError as exc:
        raise InitDataError("invalid_user") from exc
    if not isinstance(user, dict):
        raise InitDataError("invalid_user")

    telegram_id = user.get("id")
    if not isinstance(telegram_id, int) or isinstance(telegram_id, bool) or telegram_id <= 0:
        raise InitDataError("invalid_user")

    username = user.get("username")
    language_code = user.get("language_code")
    language = (
        "fa" if isinstance(language_code, str) and language_code.lower().startswith("fa") else "en"
    )
    return TelegramUser(
        id=telegram_id,
        username=username if isinstance(username, str) else None,
        language=language,
    )
