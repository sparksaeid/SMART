"""Redis-backed fixed-window rate limiting with a 429 envelope."""

from __future__ import annotations

import hashlib
import time

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from smart_core.config import Settings
from smart_core.errors import ErrorCode, ErrorDetail, ErrorResponse
from smart_core.logging import get_logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

logger = get_logger(__name__)

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _identity(request: Request) -> str:
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        token = authorization[7:]
        if token:
            return hashlib.sha256(token.encode("utf-8")).hexdigest()[:32]
    return _client_ip(request)


def _rate_limited_response(request: Request, retry_after: int, scope: str) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(
            code=str(ErrorCode.RATE_LIMITED),
            message="Too many requests",
            details={"scope": scope},
            request_id=str(getattr(request.state, "request_id", "")),
        )
    )
    return JSONResponse(
        status_code=429,
        content=body.model_dump(mode="json"),
        headers={"Retry-After": str(max(1, retry_after))},
    )


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, *, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if request.method == "OPTIONS" or not request.url.path.startswith("/api/"):
            return await call_next(request)

        redis = getattr(request.app.state, "redis", None)
        if redis is None:
            return await call_next(request)

        if request.url.path == "/api/v1/auth/telegram":
            limit = self.settings.rate_limit_auth_per_minute
            scope = "auth"
            identity = _client_ip(request)
        elif request.method in _WRITE_METHODS:
            limit = self.settings.rate_limit_write_per_minute
            scope = "write"
            identity = _identity(request)
        else:
            limit = self.settings.rate_limit_read_per_minute
            scope = "read"
            identity = _identity(request)

        window = self.settings.rate_limit_window_seconds
        bucket = int(time.time() // window)
        key = f"smart:ratelimit:{scope}:{identity}:{bucket}"

        try:
            count = int(await redis.incr(key))
            if count == 1:
                await redis.expire(key, window)
            if count > limit:
                retry_after = int(await redis.ttl(key))
                if retry_after < 0:
                    retry_after = window
                return _rate_limited_response(request, retry_after, scope)
        except Exception as exc:  # pragma: no cover - Redis outage policy
            logger.warning("rate_limit_unavailable", error=type(exc).__name__)

        return await call_next(request)
