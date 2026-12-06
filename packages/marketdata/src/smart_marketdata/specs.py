"""Paper symbol specifications for backtests before broker metadata is wired."""

from __future__ import annotations

from decimal import Decimal

from smart_marketdata.symbols import SymbolNotFound
from smart_marketdata.types import SymbolSpec


def _fx(symbol: str, *, digits: int = 5) -> SymbolSpec:
    return SymbolSpec(
        symbol=symbol,
        digits=digits,
        point=Decimal(1).scaleb(-digits),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


PAPER_SPECS: dict[str, SymbolSpec] = {
    "EURUSD": _fx("EURUSD"),
    "GBPUSD": _fx("GBPUSD"),
    "AUDUSD": _fx("AUDUSD"),
    "NZDUSD": _fx("NZDUSD"),
    "USDCAD": _fx("USDCAD"),
    "USDCHF": _fx("USDCHF"),
    "USDJPY": _fx("USDJPY", digits=3),
    "XAUUSD": SymbolSpec(
        symbol="XAUUSD",
        digits=2,
        point=Decimal("0.01"),
        contract_size=Decimal("100"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("50"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    ),
}


def paper_spec(symbol: str) -> SymbolSpec:
    # shortcut: fixed paper specs until broker symbol metadata lands in P6.
    spec = PAPER_SPECS.get(symbol.strip().upper())
    if spec is None:
        raise SymbolNotFound(symbol)
    return spec
