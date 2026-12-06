"""Internal market-data coverage endpoint."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from smart_core.errors import AppError, ErrorCode
from smart_marketdata.service import CoverageLookupError
from smart_marketdata.types import Timeframe

from smart_api.auth.dependencies import get_current_user
from smart_api.models.user import User
from smart_api.schemas.data import CoverageResponse
from smart_api.services.data_coverage import coverage_response

router = APIRouter(prefix="/data", tags=["data"])


@router.get("/coverage", response_model=CoverageResponse)
async def get_coverage(
    symbol: str,
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
    request: Request,
    _user: Annotated[User, Depends(get_current_user)],
) -> CoverageResponse:
    try:
        return coverage_response(request.app.state.settings, symbol, timeframe, start, end)
    except ValueError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc), status_code=422) from exc
    except CoverageLookupError as exc:
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "Coverage data is unavailable",
            status_code=500,
        ) from exc
