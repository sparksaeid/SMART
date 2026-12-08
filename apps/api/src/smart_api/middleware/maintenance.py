"""Reject non-admin API traffic while maintenance mode is on."""

from __future__ import annotations

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from smart_core.errors import ErrorCode, ErrorDetail, ErrorResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from smart_api.services.maintenance import read_maintenance

_EXEMPT_PREFIXES = ("/api/v1/admin", "/api/v1/auth")


class MaintenanceMiddleware(BaseHTTPMiddleware):
    """Returns the maintenance envelope with both localized messages."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path
        if not path.startswith("/api/") or any(
            path.startswith(prefix) for prefix in _EXEMPT_PREFIXES
        ):
            return await call_next(request)
        redis = getattr(request.app.state, "redis", None)
        if redis is None or not getattr(request.app.state, "maintenance_available", False):
            return await call_next(request)
        state = await read_maintenance(redis)
        if not state.enabled:
            return await call_next(request)
        body = ErrorResponse(
            error=ErrorDetail(
                code=str(ErrorCode.MAINTENANCE),
                message="Platform is under maintenance",
                details={
                    "message_en": state.message_en,
                    "message_fa": state.message_fa,
                },
                request_id=str(getattr(request.state, "request_id", "")),
            )
        )
        return JSONResponse(
            status_code=503,
            content=body.model_dump(mode="json"),
            headers={"Retry-After": "300"},
        )
