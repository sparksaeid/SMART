"""Unit tests for access-token creation and verification."""

from __future__ import annotations

import time
import uuid

import jwt as pyjwt
import pytest
from smart_api.auth.jwt import TokenError, create_access_token, decode_access_token

SECRET = "s" * 32


def test_create_and_decode_round_trip() -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id, SECRET, ttl_minutes=15)
    claims = decode_access_token(token, SECRET)

    assert claims.subject == str(user_id)
    assert claims.expires_at - claims.issued_at == 15 * 60
    assert claims.token_id


def test_wrong_secret_is_rejected() -> None:
    token = create_access_token(uuid.uuid4(), SECRET)
    with pytest.raises(TokenError) as error:
        decode_access_token(token, "x" * 32)
    assert error.value.code == "invalid"


def test_expired_token_is_rejected() -> None:
    token = create_access_token(
        uuid.uuid4(),
        SECRET,
        ttl_minutes=15,
        now=int(time.time()) - 3_600,
    )
    with pytest.raises(TokenError) as error:
        decode_access_token(token, SECRET)
    assert error.value.code == "expired"


def test_malformed_token_is_rejected() -> None:
    with pytest.raises(TokenError) as error:
        decode_access_token("not-a-token", SECRET)
    assert error.value.code == "invalid"


def test_token_missing_jti_is_rejected() -> None:
    now = int(time.time())
    token = pyjwt.encode(
        {"sub": str(uuid.uuid4()), "iat": now, "exp": now + 900, "iss": "smart"},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(TokenError) as error:
        decode_access_token(token, SECRET)
    assert error.value.code == "invalid"
