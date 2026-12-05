"""Short-lived HS256 access tokens for verified Telegram users."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import jwt as pyjwt
from jwt import ExpiredSignatureError, InvalidTokenError

_ISSUER = "smart"
_ALGORITHM = "HS256"


class TokenError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class TokenClaims:
    subject: str
    token_id: str
    issued_at: int
    expires_at: int


def create_access_token(
    user_id: uuid.UUID | str,
    secret: str,
    ttl_minutes: int = 15,
    *,
    now: int | None = None,
    token_id: str | None = None,
) -> str:
    issued_at = int(time.time()) if now is None else now
    payload = {
        "sub": str(user_id),
        "jti": token_id or uuid.uuid4().hex,
        "iat": issued_at,
        "exp": issued_at + ttl_minutes * 60,
        "iss": _ISSUER,
    }
    return pyjwt.encode(payload, secret, algorithm=_ALGORITHM)


def decode_access_token(token: str, secret: str) -> TokenClaims:
    try:
        payload = pyjwt.decode(
            token,
            secret,
            algorithms=[_ALGORITHM],
            issuer=_ISSUER,
            options={"require": ["sub", "jti", "iat", "exp", "iss"]},
        )
    except ExpiredSignatureError as exc:
        raise TokenError("expired") from exc
    except InvalidTokenError as exc:
        raise TokenError("invalid") from exc

    subject = payload.get("sub")
    token_id = payload.get("jti")
    issued_at = payload.get("iat")
    expires_at = payload.get("exp")
    if (
        not isinstance(subject, str)
        or not isinstance(token_id, str)
        or not isinstance(issued_at, int)
        or not isinstance(expires_at, int)
    ):
        raise TokenError("invalid")
    return TokenClaims(
        subject=subject,
        token_id=token_id,
        issued_at=issued_at,
        expires_at=expires_at,
    )
