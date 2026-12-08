"""Admin-only CSV import, coverage, quality, re-sync and market data health."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from smart_core.errors import AppError, ErrorCode
from smart_marketdata.csv_import import CsvImporter, CsvImportError
from smart_marketdata.provider import MarketDataError
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Timeframe
from smart_worker.jobs.data_sync import DataSyncError, SyncLocked
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.audit import write_audit
from smart_api.auth.admin import get_admin_user
from smart_api.deps import get_session
from smart_api.models.user import User
from smart_api.schemas.admin_data import (
    CoverageMapResponse,
    CsvImportRequest,
    CsvImportResponse,
    DataHealthResponse,
    QualityReportResponse,
    ResyncRequest,
    ResyncResponse,
)
from smart_api.services.admin_data import (
    DataAdminError,
    coverage_map,
    quality_report,
    resync,
)
from smart_api.services.data_health import health_items

router = APIRouter(prefix="/admin/data", tags=["admin-data"])


@router.post("/import", response_model=CsvImportResponse)
async def import_csv(
    payload: CsvImportRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CsvImportResponse:
    settings = request.app.state.settings
    store = ParquetCandleStore(settings.data_dir / "candles", broker="paper")
    importer = CsvImporter(settings.data_dir, store, broker="paper")
    try:
        summary = await asyncio.to_thread(
            importer.import_csv,
            payload.symbol,
            payload.timeframe,
            payload.csv,
        )
    except CsvImportError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    await write_audit(
        session,
        actor_id=admin.id,
        action="admin.data_import",
        entity="market_data",
        entity_id=f"{summary.symbol}:{summary.timeframe.value}",
        diff={
            "rows": summary.rows,
            "start": summary.start.isoformat(),
            "end": summary.end.isoformat(),
            "provenance": summary.provenance,
        },
        request=request,
    )
    await session.commit()
    return CsvImportResponse(
        symbol=summary.symbol,
        timeframe=summary.timeframe.value,
        rows=summary.rows,
        start=summary.start,
        end=summary.end,
        imported_at=summary.imported_at,
        provenance=summary.provenance,
    )


@router.get("/coverage", response_model=CoverageMapResponse)
async def data_coverage(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
) -> CoverageMapResponse:
    return coverage_map(request.app.state.settings)


@router.get("/quality", response_model=QualityReportResponse)
async def data_quality(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
    symbol: Annotated[str, Query(min_length=3, max_length=20)],
    timeframe: Annotated[Timeframe, Query()],
    start: Annotated[datetime, Query()],
    end: Annotated[datetime, Query()],
) -> QualityReportResponse:
    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "start and end must be aware and end must be after start",
            status_code=422,
        )
    return quality_report(
        request.app.state.settings,
        symbol,
        timeframe,
        start.astimezone(UTC),
        end.astimezone(UTC),
    )


@router.post("/resync", response_model=ResyncResponse)
async def data_resync(
    payload: ResyncRequest,
    request: Request,
    admin: Annotated[User, Depends(get_admin_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResyncResponse:
    try:
        result = await resync(
            request.app.state.settings,
            request.app.state.data_provider,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            start=payload.start,
            end=payload.end,
        )
    except MarketDataError as exc:
        raise AppError(ErrorCode.BROKER_UNAVAILABLE, str(exc), status_code=503) from exc
    except SyncLocked as exc:
        raise AppError(ErrorCode.CONFLICT, "re-sync already running", status_code=409) from exc
    except DataSyncError as exc:
        raise AppError(ErrorCode.INTERNAL_ERROR, str(exc), status_code=502) from exc
    except DataAdminError as exc:
        status = 504 if "timed out" in str(exc) else 409
        raise AppError(ErrorCode.CONFLICT, str(exc), status_code=status) from exc
    await write_audit(
        session,
        actor_id=admin.id,
        action="admin.data_resync",
        entity="market_data",
        entity_id=f"{result.symbol}:{result.timeframe.value}",
        diff={
            "start": payload.start.isoformat(),
            "end": payload.end.isoformat(),
            "written": result.written,
            "total_rows": result.total_rows,
            "data_version": result.data_version,
        },
        request=request,
    )
    await session.commit()
    return ResyncResponse(
        symbol=result.symbol,
        timeframe=result.timeframe.value,
        written=result.written,
        total_rows=result.total_rows,
        data_version=result.data_version,
        quality_flags=list(result.quality_flags),
    )


@router.get("/health", response_model=DataHealthResponse)
async def data_health(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
) -> DataHealthResponse:
    return DataHealthResponse(items=health_items(request.app.state.settings))
