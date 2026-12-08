"""Audit every admin mutation and denied admin attempt."""

from __future__ import annotations

from uuid import UUID

from fastapi import Request, Response
from smart_core.logging import get_logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from smart_api.audit import write_audit
from smart_api.auth.jwt import TokenError, decode_access_token

logger = get_logger(__name__)

_ADMIN_PREFIX = "/api/v1/admin"
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class AdminAuditMiddleware(BaseHTTPMiddleware):
    """Writes one redacted audit row per admin mutation or denied request."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        if not request.url.path.startswith(_ADMIN_PREFIX):
            return response
        if request.method not in _WRITE_METHODS and response.status_code < 400:
            return response
        actor_id = _actor(request)
        if actor_id is None:
            return response
        try:
            async with request.app.state.session_factory() as session:
                await write_audit(
                    session,
                    actor_id=actor_id,
                    action="admin.request",
                    entity=_entity(request.url.path),
                    entity_id=request.url.path[:64],
                    diff={
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                    },
                    request=request,
                )
                await session.commit()
        except Exception:
            logger.warning(
                "admin_audit_write_failed",
                path=request.url.path,
                actor_id=str(actor_id),
                exc_info=True,
            )
        return response


def _actor(request: Request) -> UUID | None:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None
    token = authorization[7:]
    if not token:
        return None
    secret = request.app.state.settings.jwt_secret.get_secret_value()
    try:
        claims = decode_access_token(token, secret)
        return UUID(claims.subject)
    except (TokenError, ValueError):
        return None


def _entity(path: str) -> str:
    remainder = path[len(_ADMIN_PREFIX) :].strip("/")
    segment = remainder.split("/", 1)[0]
    return f"admin:{segment}" if segment else "admin"
