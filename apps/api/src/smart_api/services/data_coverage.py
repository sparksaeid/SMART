"""Map persisted market-data coverage to the API contract."""

from __future__ import annotations

from datetime import datetime

from smart_core.config import Settings
from smart_marketdata.service import CoverageDecision, CoverageService
from smart_marketdata.types import Timeframe

from smart_api.schemas.data import CoverageResponse

DEFAULT_BROKER = "paper"


def coverage_response(
    settings: Settings,
    symbol: str,
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
) -> CoverageResponse:
    decision = CoverageService(settings.data_dir, broker=DEFAULT_BROKER).check(
        symbol, timeframe, start, end
    )
    return _response(decision)


def _response(decision: CoverageDecision) -> CoverageResponse:
    return CoverageResponse(
        symbol=decision.symbol,
        timeframe=decision.timeframe.value,
        start=decision.start,
        end=decision.end,
        covered=decision.covered,
        data_version=decision.data_version,
        available_start=decision.available_start,
        available_end=decision.available_end,
        quality_flags=list(decision.quality_flags),
    )
