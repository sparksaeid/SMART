"""Unit tests for Telegram initData verification."""

from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import urlencode

import pytest
from smart_api.auth.telegram import (
    InitDataError,
    _data_check_string,
    _secret_key,
    verify_init_data,
)

BOT_TOKEN = "123456:test-token"
NOW = 1_700_000_000
USER = {
    "id": 42,
    "first_name": "Saeid",
    "username": "saeid",
    "language_code": "fa",
}


def make_init_data(
    *,
    auth_date: int = NOW,
    user: dict[str, object] | None = None,
    tamper_after_sign: bool = False,
) -> str:
    payload: dict[str, str] = {
        "auth_date": str(auth_date),
        "query_id": "AAH-test-query",
        "user": json.dumps(user or USER, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(payload.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    payload["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()

    if tamper_after_sign:
        payload["user"] = json.dumps({**USER, "id": 99}, separators=(",", ":"))
    return urlencode(payload)


def test_telegram_hmac_algorithm_known_vector() -> None:
    assert _secret_key(BOT_TOKEN).hex() == (
        "5a926f0c3b7c936608f049d8305c3b0fa66967b53d90a0df3ca72d6d77b923e6"
    )
    payload = {
        "auth_date": str(NOW),
        "query_id": "AAH-test-query",
        "user": json.dumps(USER, separators=(",", ":")),
    }
    check_string = _data_check_string(list(payload.items()))
    digest = hmac.new(_secret_key(BOT_TOKEN), check_string.encode(), hashlib.sha256).hexdigest()
    assert digest == "a29a3f691e835a663ae112c5ba0a771c420d120d6a09f83823770bea8b875c8b"


def test_valid_init_data_returns_identity() -> None:
    identity = verify_init_data(make_init_data(), BOT_TOKEN, now=NOW)
    assert identity.id == 42
    assert identity.username == "saeid"
    assert identity.language == "fa"


def test_english_language_code_maps_to_en() -> None:
    user = {**USER, "language_code": "en-US"}
    identity = verify_init_data(make_init_data(user=user), BOT_TOKEN, now=NOW)
    assert identity.language == "en"


def test_signature_field_without_including_it_in_the_hash_is_accepted() -> None:
    payload = {
        "auth_date": str(NOW),
        "query_id": "AAH-test-query",
        "user": json.dumps(USER, separators=(",", ":")),
        "signature": "dummy-ed25519-signature",
    }
    check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(payload.items()) if key != "signature"
    )
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    payload["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()

    identity = verify_init_data(urlencode(payload), BOT_TOKEN, now=NOW)
    assert identity.id == 42


def test_tampered_payload_is_rejected() -> None:
    with pytest.raises(InitDataError) as error:
        verify_init_data(make_init_data(tamper_after_sign=True), BOT_TOKEN, now=NOW)
    assert error.value.code == "invalid_hash"


def test_expired_init_data_is_rejected() -> None:
    with pytest.raises(InitDataError) as error:
        verify_init_data(make_init_data(auth_date=NOW - 90_000), BOT_TOKEN, now=NOW)
    assert error.value.code == "expired"


def test_future_init_data_is_rejected() -> None:
    with pytest.raises(InitDataError) as error:
        verify_init_data(make_init_data(auth_date=NOW + 120), BOT_TOKEN, now=NOW)
    assert error.value.code == "future_auth_date"


def test_missing_hash_is_rejected() -> None:
    unsigned = urlencode({"auth_date": str(NOW), "user": json.dumps(USER)})
    with pytest.raises(InitDataError) as error:
        verify_init_data(unsigned, BOT_TOKEN, now=NOW)
    assert error.value.code == "missing_hash"


def test_missing_user_is_rejected() -> None:
    payload = {"auth_date": str(NOW)}
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(payload.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    payload["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    with pytest.raises(InitDataError) as error:
        verify_init_data(urlencode(payload), BOT_TOKEN, now=NOW)
    assert error.value.code == "missing_user"


def test_invalid_hash_from_wrong_bot_token_is_rejected() -> None:
    with pytest.raises(InitDataError) as error:
        verify_init_data(make_init_data(), "other:token", now=NOW)
    assert error.value.code == "invalid_hash"
