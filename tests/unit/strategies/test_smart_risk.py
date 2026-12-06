"""Smart v1.0.0 stop, target, trailing, breakeven and spread tests."""

from __future__ import annotations

import importlib
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from smart_engine.types import Position, Side, SymbolSpec, Timeframe
from smart_strategy_sdk import Context as SDKContext
from smart_strategy_sdk import Intent, ModifyPosition, Nothing, Open

VERSION_DIR = Path("packages/strategies/smart/v1_0_0")
sys.path.insert(0, str(VERSION_DIR))
params_module = importlib.import_module("params")
strategy_module = importlib.import_module("strategy")
SmartParams = params_module.SmartParams
SmartStrategy = strategy_module.SmartStrategy

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def symbol_spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
    )


class RiskContext:
    def __init__(
        self,
        *,
        fast: str,
        slow: str,
        atr: str | None,
        close: str,
        spread: str,
        position: Position | None = None,
    ) -> None:
        self._ema = {2: Decimal(fast), 3: Decimal(slow)}
        self._atr = Decimal(atr) if atr is not None else None
        self._close = Decimal(close)
        self._spread = Decimal(spread)
        self.position = position
        self.symbol = "EURUSD"
        self.timeframe = Timeframe.M15
        self.now = NOW
        self.symbol_spec = symbol_spec()

    def ema(self, period: int) -> Decimal | None:
        return self._ema.get(period)

    def atr(self, period: int) -> Decimal | None:
        del period
        return self._atr

    def bar(self, offset: int = 0) -> Any:
        del offset
        return SimpleNamespace(close=self._close, spread=self._spread)


def strategy(**overrides: Any) -> Any:
    values: dict[str, Any] = {
        "fast_ema": 2,
        "slow_ema": 3,
        "atr_period": 14,
        "atr_multiplier": 2.0,
        "tp_rr": 3.0,
        "use_trend_filter": False,
        "use_trailing": False,
        "use_breakeven": False,
        "max_spread_pips": 2.0,
    }
    values.update(overrides)
    return SmartStrategy(SmartParams(**values))


def crossed_up(
    smart: Any,
    *,
    atr: str | None = "0.0010",
    spread: str = "0.0001",
) -> list[Intent]:
    smart.on_bar(
        cast(SDKContext, RiskContext(fast="1", slow="2", atr=atr, close="1.1", spread=spread))
    )
    return cast(
        list[Intent],
        smart.on_bar(
            cast(SDKContext, RiskContext(fast="3", slow="2", atr=atr, close="1.1", spread=spread))
        ),
    )


def crossed_down(
    smart: Any,
    *,
    atr: str | None = "0.0010",
    spread: str = "0.0001",
) -> list[Intent]:
    smart.on_bar(
        cast(SDKContext, RiskContext(fast="3", slow="2", atr=atr, close="1.1", spread=spread))
    )
    return cast(
        list[Intent],
        smart.on_bar(
            cast(SDKContext, RiskContext(fast="1", slow="2", atr=atr, close="1.1", spread=spread))
        ),
    )


def test_long_and_short_stops_and_targets_match_the_formula() -> None:
    long_intents = crossed_up(strategy())
    assert len(long_intents) == 1
    long_open = long_intents[0]
    assert isinstance(long_open, Open)
    assert long_open.side is Side.BUY
    assert long_open.stop_loss == Decimal("1.0980")
    assert long_open.take_profit == Decimal("1.1060")

    short_intents = crossed_down(strategy())
    assert len(short_intents) == 1
    short_open = short_intents[0]
    assert isinstance(short_open, Open)
    assert short_open.side is Side.SELL
    assert short_open.stop_loss == Decimal("1.1020")
    assert short_open.take_profit == Decimal("1.0940")


def test_max_spread_and_missing_atr_block_new_entries() -> None:
    spread_blocked = crossed_up(strategy(max_spread_pips=1.0), spread="0.0002")
    assert spread_blocked == [Nothing()]

    no_atr = crossed_up(strategy(), atr=None)
    assert no_atr == [Nothing()]


def test_breakeven_moves_the_stop_only_in_the_safe_direction() -> None:
    position = Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal("1.0980"),
    )
    smart = strategy(use_breakeven=True)
    intents = smart.on_bar(
        cast(
            SDKContext,
            RiskContext(
                fast="3",
                slow="2",
                atr="0.0010",
                close="1.1020",
                spread="0.0001",
                position=position,
            ),
        )
    )
    assert len(intents) == 1
    modify = intents[0]
    assert isinstance(modify, ModifyPosition)
    assert modify.position_id == "pos-1"
    assert modify.stop_loss == Decimal("1.1000")


def test_trailing_moves_the_stop_only_when_tighter() -> None:
    position = Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal("1.0990"),
    )
    smart = strategy(use_trailing=True)
    intents = smart.on_bar(
        cast(
            SDKContext,
            RiskContext(
                fast="3",
                slow="2",
                atr="0.0010",
                close="1.1050",
                spread="0.0001",
                position=position,
            ),
        )
    )
    assert len(intents) == 1
    modify = intents[0]
    assert isinstance(modify, ModifyPosition)
    assert modify.stop_loss == Decimal("1.1035")

    tighter = Position(
        position_id="pos-2",
        symbol="EURUSD",
        side=Side.SELL,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal("1.1010"),
    )
    short_intents = smart.on_bar(
        cast(
            SDKContext,
            RiskContext(
                fast="3",
                slow="2",
                atr="0.0010",
                close="1.0950",
                spread="0.0001",
                position=tighter,
            ),
        )
    )
    assert len(short_intents) == 1
    short_modify = short_intents[0]
    assert isinstance(short_modify, ModifyPosition)
    assert short_modify.stop_loss == Decimal("1.0965")


def test_trailing_never_loosens_an_already_tighter_stop() -> None:
    long_position = Position(
        position_id="pos-1",
        symbol="EURUSD",
        side=Side.BUY,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal("1.1040"),
    )
    smart = strategy(use_trailing=True)
    long_intents = smart.on_bar(
        cast(
            SDKContext,
            RiskContext(
                fast="3",
                slow="2",
                atr="0.0010",
                close="1.1050",
                spread="0.0001",
                position=long_position,
            ),
        )
    )
    assert long_intents == [Nothing()]

    short_position = Position(
        position_id="pos-2",
        symbol="EURUSD",
        side=Side.SELL,
        quantity=Decimal("0.01"),
        average_price=Decimal("1.1000"),
        opened_at=NOW,
        stop_loss=Decimal("1.0960"),
    )
    short_intents = smart.on_bar(
        cast(
            SDKContext,
            RiskContext(
                fast="3",
                slow="2",
                atr="0.0010",
                close="1.0950",
                spread="0.0001",
                position=short_position,
            ),
        )
    )
    assert short_intents == [Nothing()]
