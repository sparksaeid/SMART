"""Smart v1.0.0 signals: EMA crossover with trend and direction filters."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, ClassVar

from params import SmartParams
from smart_core.money import ZERO
from smart_engine.types import Side
from smart_strategy_sdk import Context, Intent, Modify, Nothing, Open, Strategy

MIN_LOT = Decimal("0.01")


class SmartStrategy(Strategy):
    key = "smart"
    version = "1.0.0"
    Params = SmartParams
    params: SmartParams
    timeframes: ClassVar[list[str]] = ["M15", "M30", "H1", "H4"]
    warmup_bars = 200
    symbols_hint = None

    def __init__(self, params: SmartParams) -> None:
        super().__init__(params)
        self._prev_fast: Decimal | None = None
        self._prev_slow: Decimal | None = None
        self._prev_trend: Decimal | None = None

    def _trend_allows(
        self,
        ctx: Context,
        trend: Decimal | None,
        previous_trend: Decimal | None,
        *,
        long: bool,
    ) -> bool:
        if not self.params.use_trend_filter:
            return True
        if trend is None:
            return False
        close = ctx.bar(0).close
        if long:
            return close > trend and (previous_trend is None or trend > previous_trend)
        return close < trend and (previous_trend is None or trend < previous_trend)

    def _spread_allows(self, ctx: Context) -> bool:
        spec = ctx.symbol_spec
        if spec is None:
            return True
        spread = ctx.bar(0).spread or ZERO
        pip = spec.point * 10
        return spread / pip <= Decimal(str(self.params.max_spread_pips))

    def _entry_levels(
        self,
        ctx: Context,
        atr: Decimal,
        *,
        long: bool,
    ) -> tuple[Decimal, Decimal] | None:
        price = ctx.bar(0).close
        distance = atr * Decimal(str(self.params.atr_multiplier))
        if long:
            stop_loss = price - distance
            take_profit = price + distance * Decimal(str(self.params.tp_rr))
        else:
            stop_loss = price + distance
            take_profit = price - distance * Decimal(str(self.params.tp_rr))
        if stop_loss <= 0 or take_profit <= 0:
            return None
        return stop_loss, take_profit

    def _manage_position(self, ctx: Context, atr: Decimal | None) -> Intent:
        position = ctx.position
        if position is None or position.stop_loss is None:
            return Nothing()
        long = position.side is Side.BUY
        current = position.stop_loss
        price = ctx.bar(0).close
        candidate = current
        risk = abs(position.average_price - current)

        if self.params.use_breakeven and risk > 0:
            trigger = risk * Decimal(str(self.params.breakeven_trigger_rr))
            triggered = (
                price >= position.average_price + trigger
                if long
                else price <= position.average_price - trigger
            )
            if triggered:
                candidate = (
                    max(candidate, position.average_price)
                    if long
                    else min(candidate, position.average_price)
                )

        if self.params.use_trailing and atr is not None:
            distance = atr * Decimal(str(self.params.trailing_atr_multiplier))
            candidate = (
                max(candidate, price - distance) if long else min(candidate, price + distance)
            )

        valid = current < candidate < price if long else price < candidate < current
        if not valid or candidate == current:
            return Nothing()
        # shortcut: Modify targets the position id until the SDK gains a position-level intent.
        return Modify(order_id=position.position_id, stop_loss=candidate)

    def on_bar(self, ctx: Context) -> list[Intent]:
        fast = ctx.ema(self.params.fast_ema)
        slow = ctx.ema(self.params.slow_ema)
        trend = ctx.ema(self.params.trend_ema) if self.params.use_trend_filter else None
        atr = ctx.atr(self.params.atr_period)
        previous_fast = self._prev_fast
        previous_slow = self._prev_slow
        previous_trend = self._prev_trend
        intents: list[Intent] = [Nothing()]

        if ctx.position is not None:
            intents = [self._manage_position(ctx, atr)]
        elif fast is not None and slow is not None:
            crossed_up = (
                previous_fast is not None
                and previous_slow is not None
                and previous_fast <= previous_slow
                and fast > slow
            )
            crossed_down = (
                previous_fast is not None
                and previous_slow is not None
                and previous_fast >= previous_slow
                and fast < slow
            )
            if self._spread_allows(ctx) and atr is not None:
                levels = None
                side = Side.BUY
                if (
                    crossed_up
                    and self.params.direction in {"long", "both"}
                    and self._trend_allows(ctx, trend, previous_trend, long=True)
                ):
                    levels = self._entry_levels(ctx, atr, long=True)
                elif (
                    crossed_down
                    and self.params.direction in {"short", "both"}
                    and self._trend_allows(ctx, trend, previous_trend, long=False)
                ):
                    levels = self._entry_levels(ctx, atr, long=False)
                    side = Side.SELL
                if levels is not None:
                    intents = [
                        Open(
                            symbol=ctx.symbol,
                            side=side,
                            quantity=MIN_LOT,
                            stop_loss=levels[0],
                            take_profit=levels[1],
                        )
                    ]

        self._prev_fast = fast
        self._prev_slow = slow
        self._prev_trend = trend
        return intents

    def get_state(self) -> dict[str, Any]:
        state = super().get_state()
        state.update(
            {
                "prev_fast": _as_text(self._prev_fast),
                "prev_slow": _as_text(self._prev_slow),
                "prev_trend": _as_text(self._prev_trend),
            }
        )
        return state

    def set_state(self, state: dict[str, Any]) -> None:
        super().set_state(state)
        self._prev_fast = _as_decimal(state.get("prev_fast"))
        self._prev_slow = _as_decimal(state.get("prev_slow"))
        self._prev_trend = _as_decimal(state.get("prev_trend"))


def _as_text(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None


def _as_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))
