"""Causal indicators; every output only uses bars up to its own index."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal, localcontext

from smart_core.money import MONEY_CONTEXT, ZERO, decimal_value

from smart_engine.types import Candle

IndicatorValue = Decimal | None


def _values(values: Sequence[Decimal], *, field: str) -> list[Decimal]:
    return [decimal_value(value, field=field) for value in values]


def sma(values: Sequence[Decimal], period: int) -> list[IndicatorValue]:
    if period < 1:
        raise ValueError("SMA period must be at least 1")
    series = _values(values, field="sma value")
    result: list[IndicatorValue] = [None] * len(series)
    if len(series) < period:
        return result

    with localcontext(MONEY_CONTEXT):
        total = sum(series[:period], ZERO)
        result[period - 1] = total / period
        for index in range(period, len(series)):
            total += series[index] - series[index - period]
            result[index] = total / period
    return result


def ema(values: Sequence[Decimal], period: int) -> list[IndicatorValue]:
    if period < 1:
        raise ValueError("EMA period must be at least 1")
    series = _values(values, field="ema value")
    result: list[IndicatorValue] = [None] * len(series)
    if len(series) < period:
        return result

    with localcontext(MONEY_CONTEXT):
        previous = sum(series[:period], ZERO) / period
        result[period - 1] = previous
        alpha = Decimal(2) / (Decimal(period) + 1)
        for index in range(period, len(series)):
            previous = alpha * series[index] + (Decimal(1) - alpha) * previous
            result[index] = previous
    return result


def atr(candles: Sequence[Candle], period: int) -> list[IndicatorValue]:
    if period < 2:
        raise ValueError("ATR period must be at least 2")
    result: list[IndicatorValue] = [None] * len(candles)
    if len(candles) <= period:
        return result

    with localcontext(MONEY_CONTEXT):
        true_ranges: list[Decimal] = []
        for index in range(1, len(candles)):
            current = candles[index]
            previous_close = candles[index - 1].close
            true_ranges.append(
                max(
                    current.high - current.low,
                    abs(current.high - previous_close),
                    abs(current.low - previous_close),
                )
            )

        value = sum(true_ranges[:period], ZERO) / period
        result[period] = value
        for index in range(period + 1, len(candles)):
            value = (value * (period - 1) + true_ranges[index - 1]) / period
            result[index] = value
    return result


def _rsi(avg_gain: Decimal, avg_loss: Decimal) -> Decimal:
    if avg_loss == 0:
        return Decimal(50) if avg_gain == 0 else Decimal(100)
    ratio = avg_gain / avg_loss
    return Decimal(100) - Decimal(100) / (Decimal(1) + ratio)


def rsi(values: Sequence[Decimal], period: int) -> list[IndicatorValue]:
    if period < 2:
        raise ValueError("RSI period must be at least 2")
    series = _values(values, field="rsi value")
    result: list[IndicatorValue] = [None] * len(series)
    if len(series) <= period:
        return result

    with localcontext(MONEY_CONTEXT):
        gains: list[Decimal] = []
        losses: list[Decimal] = []
        for index in range(1, period + 1):
            change = series[index] - series[index - 1]
            gains.append(max(change, ZERO))
            losses.append(max(-change, ZERO))

        avg_gain = sum(gains, ZERO) / period
        avg_loss = sum(losses, ZERO) / period
        result[period] = _rsi(avg_gain, avg_loss)

        for index in range(period + 1, len(series)):
            change = series[index] - series[index - 1]
            gain = max(change, ZERO)
            loss = max(-change, ZERO)
            avg_gain = (avg_gain * (period - 1) + gain) / period
            avg_loss = (avg_loss * (period - 1) + loss) / period
            result[index] = _rsi(avg_gain, avg_loss)
    return result
