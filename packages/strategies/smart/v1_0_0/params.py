"""Smart v1.0.0 parameters with flat UI/i18n hints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator
from smart_strategy_sdk import StrategyParams


def _extra(
    ui: str,
    en_title: str,
    en_description: str,
    fa_title: str,
    fa_description: str,
    *,
    unit: str | None = None,
    step: int | float | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ui": ui,
        "i18n": {
            "en": {"title": en_title, "description": en_description},
            "fa": {"title": fa_title, "description": fa_description},
        },
    }
    if unit is not None:
        payload["unit"] = unit
    if step is not None:
        payload["step"] = step
    return payload


class SmartParams(StrategyParams):
    fast_ema: int = Field(
        default=20,
        ge=2,
        le=200,
        json_schema_extra=_extra(
            "number",
            "Fast EMA",
            "Fast EMA period for the crossover.",
            "EMA سریع",
            "دوره‌ی EMA سریع برای کراس.",
            unit="bars",
            step=1,
        ),
    )
    slow_ema: int = Field(
        default=50,
        ge=3,
        le=500,
        json_schema_extra=_extra(
            "number",
            "Slow EMA",
            "Slow EMA period for the crossover.",
            "EMA کند",
            "دوره‌ی EMA کند برای کراس.",
            unit="bars",
            step=1,
        ),
    )
    use_trend_filter: bool = Field(
        default=True,
        json_schema_extra=_extra(
            "switch",
            "Trend filter",
            "Only trade in the direction of the trend EMA.",
            "فیلتر روند",
            "فقط هم‌جهت با EMA روند معامله کن.",
        ),
    )
    trend_ema: int = Field(
        default=200,
        ge=50,
        le=1000,
        json_schema_extra=_extra(
            "number",
            "Trend EMA",
            "Long-term EMA used by the trend filter.",
            "EMA روند",
            "EMA بلندمدت برای فیلتر روند.",
            unit="bars",
            step=10,
        ),
    )
    atr_period: int = Field(
        default=14,
        ge=2,
        le=100,
        json_schema_extra=_extra(
            "number",
            "ATR period",
            "ATR lookback for stops and trailing.",
            "دوره‌ی ATR",
            "بازه‌ی ATR برای حد ضرر و تریلینگ.",
            unit="bars",
            step=1,
        ),
    )
    atr_multiplier: float = Field(
        default=2.0,
        ge=0.5,
        le=10.0,
        json_schema_extra=_extra(
            "slider",
            "ATR stop multiplier",
            "Stop distance as a multiple of ATR.",
            "ضریب ATR حد ضرر",
            "فاصله‌ی حد ضرر به‌صورت ضریبی از ATR.",
            unit="x",
            step=0.1,
        ),
    )
    tp_rr: float = Field(
        default=2.0,
        ge=0.5,
        le=10.0,
        json_schema_extra=_extra(
            "slider",
            "Take-profit R",
            "Take profit as a multiple of the stop distance.",
            "سود R",
            "حد سود به‌صورت ضریبی از فاصله‌ی حد ضرر.",
            unit="R",
            step=0.1,
        ),
    )
    use_trailing: bool = Field(
        default=True,
        json_schema_extra=_extra(
            "switch",
            "ATR trailing",
            "Trail the stop with ATR after entry.",
            "تریلینگ ATR",
            "حد ضرر را با ATR دنبال کن.",
        ),
    )
    trailing_atr_multiplier: float = Field(
        default=1.5,
        ge=0.5,
        le=10.0,
        json_schema_extra=_extra(
            "slider",
            "Trailing ATR",
            "Trailing distance as a multiple of ATR.",
            "ATR تریلینگ",
            "فاصله‌ی تریلینگ به‌صورت ضریبی از ATR.",
            unit="x",
            step=0.1,
        ),
    )
    use_breakeven: bool = Field(
        default=True,
        json_schema_extra=_extra(
            "switch",
            "Breakeven",
            "Move the stop to entry after the trigger.",
            "بریک‌ایون",
            "بعد از تریگر، حد ضرر را به نقطه‌ی ورود منتقل کن.",
        ),
    )
    breakeven_trigger_rr: float = Field(
        default=1.0,
        ge=0.0,
        le=5.0,
        json_schema_extra=_extra(
            "slider",
            "Breakeven trigger",
            "R multiple that triggers breakeven.",
            "تریگر بریک‌ایون",
            "ضریب R که بریک‌ایون را فعال می‌کند.",
            unit="R",
            step=0.1,
        ),
    )
    direction: Literal["long", "short", "both"] = Field(
        default="both",
        json_schema_extra=_extra(
            "segmented",
            "Direction",
            "Allowed trade direction.",
            "جهت",
            "جهت مجاز معامله.",
        ),
    )
    max_spread_pips: float = Field(
        default=2.0,
        ge=0.0,
        le=50.0,
        json_schema_extra=_extra(
            "slider",
            "Max spread",
            "Block new entries when the spread is wider.",
            "حداکثر اسپرد",
            "وقتی اسپرد بیشتر است، ورود جدید را مسدود کن.",
            unit="pips",
            step=0.1,
        ),
    )
    risk_percent: float = Field(
        default=1.0,
        ge=0.1,
        le=5.0,
        json_schema_extra=_extra(
            "slider",
            "Risk per trade",
            "Account risk per trade.",
            "ریسک هر معامله",
            "ریسک حساب در هر معامله.",
            unit="%",
            step=0.1,
        ),
    )

    @model_validator(mode="after")
    def _validate_periods(self) -> SmartParams:
        if self.fast_ema >= self.slow_ema:
            raise ValueError("fast_ema must be less than slow_ema")
        if self.use_trend_filter and self.trend_ema <= self.slow_ema:
            raise ValueError("trend_ema must be greater than slow_ema")
        return self
