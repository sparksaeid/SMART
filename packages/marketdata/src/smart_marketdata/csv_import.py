"""CSV gap-fill import with provenance."""

from __future__ import annotations

import csv
import io
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from smart_marketdata.coverage import Coverage, CoverageRange, Manifest
from smart_marketdata.store import ParquetCandleStore
from smart_marketdata.types import Candle, Timeframe

_REQUIRED = {"open_time", "open", "high", "low", "close"}


class CsvImportError(ValueError):
    """The CSV cannot be parsed into candles."""


@dataclass(frozen=True, slots=True)
class ImportSummary:
    symbol: str
    timeframe: Timeframe
    rows: int
    start: datetime
    end: datetime
    imported_at: datetime
    provenance: str


def parse_candles_csv(
    payload: str | bytes,
    *,
    symbol: str | None = None,
    timeframe: Timeframe | None = None,
) -> list[Candle]:
    text = payload.decode("utf-8-sig") if isinstance(payload, bytes) else payload
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise CsvImportError("CSV header is missing")
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
    missing = _REQUIRED - set(reader.fieldnames)
    if missing:
        raise CsvImportError(f"CSV missing columns: {sorted(missing)}")

    candles: list[Candle] = []
    for line, row in enumerate(reader, start=2):
        if not any((value or "").strip() for value in row.values()):
            continue
        try:
            row_symbol = (row.get("symbol") or symbol or "").strip().upper()
            row_timeframe = row.get("timeframe") or (timeframe.value if timeframe else "")
            if not row_symbol or not row_timeframe:
                raise ValueError("symbol and timeframe are required")
            open_time = datetime.fromisoformat(row["open_time"].strip())
            if open_time.tzinfo is None:
                open_time = open_time.replace(tzinfo=UTC)
            spread = (row.get("spread") or "").strip()
            candles.append(
                Candle(
                    symbol=row_symbol,
                    timeframe=Timeframe(row_timeframe),
                    open_time=open_time,
                    open=Decimal(row["open"].strip()),
                    high=Decimal(row["high"].strip()),
                    low=Decimal(row["low"].strip()),
                    close=Decimal(row["close"].strip()),
                    tick_volume=int((row.get("tick_volume") or "0").strip()),
                    spread=Decimal(spread) if spread else None,
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise CsvImportError(f"row {line}: {exc}") from exc
    if not candles:
        raise CsvImportError("CSV has no candle rows")
    symbols = {candle.symbol for candle in candles}
    timeframes = {candle.timeframe for candle in candles}
    if len(symbols) != 1 or len(timeframes) != 1:
        raise CsvImportError("CSV rows must share one symbol and timeframe")
    if symbol is not None and symbols != {symbol.strip().upper()}:
        raise CsvImportError("CSV symbol does not match the request")
    if timeframe is not None and timeframes != {timeframe}:
        raise CsvImportError("CSV timeframe does not match the request")
    return candles


class CsvImporter:
    def __init__(
        self, root: str | Path, store: ParquetCandleStore, *, broker: str = "paper"
    ) -> None:
        self._root = Path(root)
        self._store = store
        self._broker = broker.strip()

    def import_csv(
        self,
        symbol: str,
        timeframe: Timeframe,
        payload: str | bytes,
        *,
        imported_at: datetime | None = None,
    ) -> ImportSummary:
        normalized = symbol.strip().upper()
        candles = parse_candles_csv(payload, symbol=normalized, timeframe=timeframe)
        self._store.write(normalized, timeframe, candles)
        imported = imported_at or datetime.now(UTC)
        provenance = self._root / "imports" / self._broker / f"{normalized}-{timeframe.value}.json"
        summary = ImportSummary(
            symbol=normalized,
            timeframe=timeframe,
            rows=len(candles),
            start=min(candle.open_time for candle in candles),
            end=max(candle.close_time for candle in candles),
            imported_at=imported,
            provenance=provenance.relative_to(self._root).as_posix(),
        )
        _write_json(
            provenance,
            {
                "broker": self._broker,
                "symbol": normalized,
                "timeframe": timeframe.value,
                "rows": summary.rows,
                "start": summary.start.isoformat(),
                "end": summary.end.isoformat(),
                "imported_at": imported.isoformat(),
                "source": "csv",
            },
        )
        self._update_manifest(normalized, timeframe, summary, imported)
        return summary

    def _update_manifest(
        self,
        symbol: str,
        timeframe: Timeframe,
        summary: ImportSummary,
        imported: datetime,
    ) -> None:
        path = self._root / "manifests" / self._broker / f"{symbol}-{timeframe.value}.json"
        entries: dict[str, Coverage] = {}
        if path.exists():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                for key, raw in payload.get("entries", {}).items():
                    entries[key] = Coverage(
                        symbol=raw["symbol"],
                        timeframe=Timeframe(raw["timeframe"]),
                        ranges=tuple(
                            CoverageRange(
                                datetime.fromisoformat(item["start"]),
                                datetime.fromisoformat(item["end"]),
                            )
                            for item in raw["ranges"]
                        ),
                        rows=int(raw.get("rows", 0)),
                        last_sync=(
                            datetime.fromisoformat(raw["last_sync"])
                            if raw.get("last_sync")
                            else None
                        ),
                        quality_flags=tuple(raw.get("quality_flags", [])),
                    )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                entries = {}
        key = f"{symbol}:{timeframe.value}"
        previous = entries.get(key)
        entries[key] = Coverage(
            symbol=symbol,
            timeframe=timeframe,
            ranges=(previous.ranges if previous else ())
            + (CoverageRange(summary.start, summary.end),),
            rows=(previous.rows if previous else 0) + summary.rows,
            last_sync=imported,
            quality_flags=previous.quality_flags if previous else (),
        )
        manifest = Manifest(broker=self._broker, entries=entries)
        payload = manifest.as_dict()
        payload["data_version"] = manifest.data_version
        _write_json(path, payload)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)
