"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from typing import cast
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from redis.asyncio import Redis
from smart_core.config import Settings, get_settings
from smart_core.errors import AppError, ErrorDetail, ErrorResponse
from smart_core.logging import configure_logging
from smart_marketdata.provider import MarketDataProvider
from smart_news import ForexFactoryFeed, NewsProvider
from sqlalchemy import text

from smart_api.db import create_engine, create_session_factory
from smart_api.middleware.admin_audit import AdminAuditMiddleware
from smart_api.middleware.maintenance import MaintenanceMiddleware
from smart_api.middleware.rate_limit import RateLimitMiddleware
from smart_api.middleware.security import SecurityHeadersMiddleware
from smart_api.routers.accounts import router as accounts_router
from smart_api.routers.admin_data import router as admin_data_router
from smart_api.routers.admin_flags import router as admin_flags_router
from smart_api.routers.admin_health import router as admin_health_router
from smart_api.routers.admin_instances import router as admin_instances_router
from smart_api.routers.admin_logs import router as admin_logs_router
from smart_api.routers.admin_maintenance import router as admin_maintenance_router
from smart_api.routers.admin_news import router as admin_news_router
from smart_api.routers.admin_strategies import router as admin_strategies_router
from smart_api.routers.admin_users import router as admin_users_router
from smart_api.routers.auth import router as auth_router
from smart_api.routers.backtests import router as backtests_router
from smart_api.routers.consent import router as consent_router
from smart_api.routers.data import router as data_router
from smart_api.routers.history import router as history_router
from smart_api.routers.instance_config import router as instance_config_router
from smart_api.routers.instance_versions import router as instance_versions_router
from smart_api.routers.instances import router as instances_router
from smart_api.routers.me import router as me_router
from smart_api.routers.news import router as news_router
from smart_api.routers.notifications import router as notifications_router
from smart_api.routers.settings import router as settings_router
from smart_api.routers.stats import router as stats_router
from smart_api.routers.strategies import router as strategies_router
from smart_api.services.account_stream import AccountStreamProvider, UnavailableAccountStream
from smart_api.services.backtest_queue import BacktestQueue, LazyArqQueue
from smart_api.services.broker_accounts import (
    AccountTerminator,
    AccountValidator,
    NoopAccountTerminator,
    UnavailableAccountValidator,
)
from smart_api.services.history import HistoryProvider, UnavailableHistoryProvider
from smart_api.services.marketdata import (
    UnavailableMarketDataProvider,
    build_mt5_data_provider,
)
from smart_api.services.strategy_verify import verify_strategy
from smart_api.ws.account import router as ws_account_router
from smart_api.ws.backtest import router as ws_backtest_router
from smart_api.ws.hub import ProgressHub, RedisProgressHub
from smart_api.ws.instance import router as ws_instance_router

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = cast(Settings, app.state.settings)
    engine = create_engine(settings)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    app.state.redis = redis
    try:
        await redis.ping()
        app.state.maintenance_available = True
    except Exception:
        app.state.maintenance_available = False
    if getattr(app.state, "progress_hub", None) is None:
        app.state.progress_hub = RedisProgressHub(redis)
    if getattr(app.state, "backtest_queue", None) is None:
        app.state.backtest_queue = LazyArqQueue(settings.redis_url)
    provider = getattr(app.state, "data_provider", None)
    connect = getattr(provider, "connect", None)
    if connect is not None:
        try:
            await connect()
            app.state.mt5_data_ready = True
        except Exception as exc:
            app.state.mt5_data_ready = False
            logger.warning("market_data_connect_failed", error=str(exc))
    try:
        yield
    finally:
        disconnect = getattr(provider, "disconnect", None)
        if disconnect is not None:
            with suppress(Exception):
                await disconnect()
        queue = getattr(app.state, "backtest_queue", None)
        if queue is not None:
            close = getattr(queue, "aclose", None)
            if close is not None:
                await close()
        await redis.aclose()
        await engine.dispose()


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, object] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            details=details,
            request_id=_request_id(request),
        )
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


async def _app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        raise exc
    return _error_response(
        request,
        exc.status_code,
        str(exc.code),
        exc.message,
        exc.details,
    )


async def _validation_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    return _error_response(
        request,
        422,
        "validation_error",
        "Request validation failed",
        {"fields": jsonable_encoder(exc.errors())},
    )


def create_app(
    settings: Settings | None = None,
    *,
    progress_hub: ProgressHub | None = None,
    backtest_queue: BacktestQueue | None = None,
    account_validator: AccountValidator | None = None,
    account_terminator: AccountTerminator | None = None,
    account_stream: AccountStreamProvider | None = None,
    history_provider: HistoryProvider | None = None,
    strategy_verifier: Callable[[str, str, str], None] | None = None,
    data_provider: MarketDataProvider | None = None,
    news_provider: NewsProvider | None = None,
) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(
        resolved.log_level,
        json_logs=resolved.app_env != "dev",
        log_dir=resolved.log_dir,
    )

    app = FastAPI(title="Smart API", version="1.0.0", lifespan=lifespan)
    app.state.settings = resolved
    app.state.progress_hub = progress_hub
    app.state.backtest_queue = backtest_queue
    app.state.account_validator = account_validator or UnavailableAccountValidator()
    app.state.account_terminator = account_terminator or NoopAccountTerminator()
    app.state.account_stream = account_stream or UnavailableAccountStream()
    app.state.history_provider = history_provider or UnavailableHistoryProvider()
    app.state.strategy_verifier = strategy_verifier or (
        lambda key, version, expected: verify_strategy(
            key,
            version,
            expected,
            root=resolved.strategies_dir,
        )
    )
    app.state.data_provider = (
        data_provider or build_mt5_data_provider(resolved) or UnavailableMarketDataProvider()
    )
    app.state.mt5_data_ready = data_provider is not None or not resolved.mt5_data_configured
    app.state.news_provider = news_provider or ForexFactoryFeed.from_url()
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_origin_list),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        max_age=600,
    )
    app.add_middleware(RateLimitMiddleware, settings=resolved)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(AdminAuditMiddleware)
    app.add_middleware(MaintenanceMiddleware)

    @app.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        safe = len(incoming) <= 64 and all(
            character.isalnum() or character in "-_" for character in incoming
        )
        request.state.request_id = incoming if incoming and safe else uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request.state.request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(accounts_router, prefix="/api/v1")
    app.include_router(backtests_router, prefix="/api/v1")
    app.include_router(admin_data_router, prefix="/api/v1")
    app.include_router(admin_flags_router, prefix="/api/v1")
    app.include_router(admin_health_router, prefix="/api/v1")
    app.include_router(admin_instances_router, prefix="/api/v1")
    app.include_router(admin_logs_router, prefix="/api/v1")
    app.include_router(admin_maintenance_router, prefix="/api/v1")
    app.include_router(admin_news_router, prefix="/api/v1")
    app.include_router(admin_strategies_router, prefix="/api/v1")
    app.include_router(admin_users_router, prefix="/api/v1")
    app.include_router(consent_router, prefix="/api/v1")
    app.include_router(data_router, prefix="/api/v1")
    app.include_router(history_router, prefix="/api/v1")
    app.include_router(instances_router, prefix="/api/v1")
    app.include_router(instance_config_router, prefix="/api/v1")
    app.include_router(instance_versions_router, prefix="/api/v1")
    app.include_router(me_router, prefix="/api/v1")
    app.include_router(news_router, prefix="/api/v1")
    app.include_router(notifications_router, prefix="/api/v1")
    app.include_router(settings_router, prefix="/api/v1")
    app.include_router(stats_router, prefix="/api/v1")
    app.include_router(strategies_router, prefix="/api/v1")
    app.include_router(ws_backtest_router, prefix="/api/v1")
    app.include_router(ws_account_router, prefix="/api/v1")
    app.include_router(ws_instance_router, prefix="/api/v1")

    @app.get("/healthz", tags=["ops"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/readyz", tags=["ops"])
    async def readyz(request: Request) -> Response:
        try:
            async with request.app.state.session_factory() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return JSONResponse(content={"status": "ready"})

    return app
