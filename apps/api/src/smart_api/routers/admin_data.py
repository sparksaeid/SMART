"""Admin-only CSV import and market data health."""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from smart_marketdata.csv_import import CsvImporter, CsvImportError
from smart_marketdata.store import ParquetCandleStore

from smart_api.auth.dependencies import get_admin_user
from smart_api.models.user import User
from smart_api.schemas.admin_data import (
    CsvImportRequest,
    CsvImportResponse,
    DataHealthResponse,
)
from smart_api.services.data_health import health_items

router = APIRouter(prefix="/admin/data", tags=["admin-data"])


@router.post("/import", response_model=CsvImportResponse)
async def import_csv(
    payload: CsvImportRequest,
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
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
    return CsvImportResponse(
        symbol=summary.symbol,
        timeframe=summary.timeframe.value,
        rows=summary.rows,
        start=summary.start,
        end=summary.end,
        imported_at=summary.imported_at,
        provenance=summary.provenance,
    )


@router.get("/health", response_model=DataHealthResponse)
async def data_health(
    request: Request,
    _admin: Annotated[User, Depends(get_admin_user)],
) -> DataHealthResponse:
    return DataHealthResponse(items=health_items(request.app.state.settings))
