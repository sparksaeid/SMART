"""Flat, validated risk profile used identically by backtest, paper and live."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import time
from decimal import Decimal
from enum import StrEnum
from typing import Any


class SizingMode(StrEnum):
    RISK_PERCENT = "risk_percent"
    FIXED_LOTS = "fixed_lots"
    FIXED_MONEY = "fixed_money"


class LossAction(StrEnum):
    PAUSE = "pause"
    PAUSE_DAY = "pause_day"
    STOP = "stop"


class Direction(StrEnum):
    BOTH = "both"
    LONG = "long"
    SHORT = "short"


class RiskProfileError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.reason = message


@dataclass(frozen=True, slots=True)
class RiskProfile:
    sizing_mode: SizingMode = SizingMode.RISK_PERCENT
    sizing_value: Decimal = Decimal("1")
    max_risk_per_trade_pct: Decimal = Decimal("1")
    max_total_open_risk_pct: Decimal = Decimal("5")
    max_positions: int = 3
    max_positions_per_symbol: int = 1
    max_lots: Decimal = Decimal("1")
    daily_loss_limit_pct: Decimal = Decimal("5")
    weekly_loss_limit_pct: Decimal = Decimal("10")
    loss_action: LossAction = LossAction.PAUSE
    max_drawdown_pct: Decimal = Decimal("20")
    max_trades_per_day: int = 20
    max_consecutive_losses: int = 3
    max_spread_pips: Decimal = Decimal("3")
    max_slippage_pips: Decimal = Decimal("1")
    min_free_margin_pct: Decimal = Decimal("20")
    margin_level_floor_pct: Decimal = Decimal("150")
    allowed_symbols: tuple[str, ...] = ()
    blocked_symbols: tuple[str, ...] = ()
    allowed_direction: Direction = Direction.BOTH
    require_stop_loss: bool = True
    min_stop_loss_pips: Decimal = Decimal("5")
    max_stop_loss_pips: Decimal = Decimal("200")
    profit_lock: bool = False
    friday_flat: bool = False
    friday_flat_time: time = time(20, 0)
    weekend_flat: bool = True
    preset: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "sizing_mode", SizingMode(self.sizing_mode))
        object.__setattr__(self, "loss_action", LossAction(self.loss_action))
        object.__setattr__(self, "allowed_direction", Direction(self.allowed_direction))
        object.__setattr__(self, "allowed_symbols", _symbols(self.allowed_symbols))
        object.__setattr__(self, "blocked_symbols", _symbols(self.blocked_symbols))
        if set(self.allowed_symbols) & set(self.blocked_symbols):
            raise RiskProfileError("blocked_symbols", "a symbol cannot be both allowed and blocked")
        _positive(self, "sizing_value")
        _positive(self, "max_risk_per_trade_pct")
        _positive(self, "max_total_open_risk_pct")
        _percent(self, "max_risk_per_trade_pct")
        _percent(self, "max_total_open_risk_pct")
        if self.max_total_open_risk_pct < self.max_risk_per_trade_pct:
            raise RiskProfileError(
                "max_total_open_risk_pct", "must be at least max_risk_per_trade_pct"
            )
        _positive(self, "max_lots")
        if self.max_positions < 1:
            raise RiskProfileError("max_positions", "must be at least 1")
        if not 1 <= self.max_positions_per_symbol <= self.max_positions:
            raise RiskProfileError(
                "max_positions_per_symbol", "must be between 1 and max_positions"
            )
        if self.sizing_mode is SizingMode.RISK_PERCENT:
            _percent(self, "sizing_value")
        if self.sizing_mode is SizingMode.FIXED_LOTS and self.sizing_value > self.max_lots:
            raise RiskProfileError("sizing_value", "must not exceed max_lots")
        for field in (
            "daily_loss_limit_pct",
            "weekly_loss_limit_pct",
            "max_drawdown_pct",
        ):
            _positive(self, field)
            _percent(self, field)
        if self.weekly_loss_limit_pct < self.daily_loss_limit_pct:
            raise RiskProfileError("weekly_loss_limit_pct", "must be at least daily_loss_limit_pct")
        for field, minimum in (
            ("max_trades_per_day", 1),
            ("max_consecutive_losses", 1),
        ):
            if getattr(self, field) < minimum:
                raise RiskProfileError(field, f"must be at least {minimum}")
        for field in ("max_spread_pips", "max_slippage_pips", "min_stop_loss_pips"):
            if getattr(self, field) < 0:
                raise RiskProfileError(field, "must not be negative")
        if self.max_stop_loss_pips <= 0 or self.max_stop_loss_pips < self.min_stop_loss_pips:
            raise RiskProfileError(
                "max_stop_loss_pips", "must be positive and at least the minimum"
            )
        _percent(self, "min_free_margin_pct")
        if self.margin_level_floor_pct < 100:
            raise RiskProfileError("margin_level_floor_pct", "must be at least 100")
        if not isinstance(self.friday_flat_time, time):
            raise RiskProfileError("friday_flat_time", "must be a time")

    def to_dict(self) -> dict[str, Any]:
        return {
            key: value.value
            if isinstance(value, StrEnum)
            else str(value)
            if isinstance(value, Decimal)
            else value.isoformat()
            if isinstance(value, time)
            else list(value)
            if isinstance(value, tuple)
            else value
            for key, value in asdict(self).items()
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RiskProfile:
        values = dict(data)
        values["sizing_mode"] = SizingMode(str(values.get("sizing_mode", SizingMode.RISK_PERCENT)))
        values["loss_action"] = LossAction(str(values.get("loss_action", LossAction.PAUSE)))
        values["allowed_direction"] = Direction(
            str(values.get("allowed_direction", Direction.BOTH))
        )
        for field in _DECIMAL_FIELDS:
            if field in values:
                values[field] = Decimal(str(values[field]))
        if "friday_flat_time" in values:
            values["friday_flat_time"] = time.fromisoformat(str(values["friday_flat_time"]))
        for field in ("allowed_symbols", "blocked_symbols"):
            if field in values:
                values[field] = tuple(values[field])
        return cls(**values)

    def clamped(self, caps: RiskCaps) -> ClampResult:
        return clamp(self, caps)


@dataclass(frozen=True, slots=True)
class RiskCaps:
    max_risk_per_trade_pct: Decimal = Decimal("2")
    max_total_open_risk_pct: Decimal = Decimal("10")
    max_positions: int = 5
    max_positions_per_symbol: int = 2
    max_lots: Decimal = Decimal("2")
    max_daily_loss_limit_pct: Decimal = Decimal("10")
    max_weekly_loss_limit_pct: Decimal = Decimal("20")
    max_drawdown_pct: Decimal = Decimal("30")
    max_trades_per_day: int = 40
    max_consecutive_losses: int = 5
    max_spread_pips: Decimal = Decimal("5")
    max_slippage_pips: Decimal = Decimal("2")
    min_free_margin_pct: Decimal = Decimal("10")
    margin_level_floor_pct: Decimal = Decimal("120")
    min_stop_loss_pips: Decimal = Decimal("1")
    max_stop_loss_pips: Decimal = Decimal("500")

    def to_dict(self) -> dict[str, Any]:
        return {
            key: str(value) if isinstance(value, Decimal) else value
            for key, value in asdict(self).items()
        }


@dataclass(frozen=True, slots=True)
class ClampedField:
    field: str
    requested: Any
    effective: Any


@dataclass(frozen=True, slots=True)
class ClampResult:
    profile: RiskProfile
    clamped: tuple[ClampedField, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile": self.profile.to_dict(),
            "clamped": [
                {
                    "field": item.field,
                    "requested": str(item.requested),
                    "effective": str(item.effective),
                }
                for item in self.clamped
            ],
        }


def clamp(profile: RiskProfile, caps: RiskCaps) -> ClampResult:
    changes: list[ClampedField] = []
    positions = min(profile.max_positions, caps.max_positions)
    per_symbol = min(profile.max_positions_per_symbol, caps.max_positions_per_symbol, positions)
    if positions != profile.max_positions or per_symbol != profile.max_positions_per_symbol:
        if positions != profile.max_positions:
            changes.append(ClampedField("max_positions", profile.max_positions, positions))
        if per_symbol != profile.max_positions_per_symbol:
            changes.append(
                ClampedField(
                    "max_positions_per_symbol",
                    profile.max_positions_per_symbol,
                    per_symbol,
                )
            )
        profile = replace(
            profile,
            max_positions=positions,
            max_positions_per_symbol=per_symbol,
        )
    effective = profile
    ceilings: tuple[tuple[str, Any], ...] = (
        ("max_risk_per_trade_pct", caps.max_risk_per_trade_pct),
        ("max_total_open_risk_pct", caps.max_total_open_risk_pct),
        ("max_lots", caps.max_lots),
        ("daily_loss_limit_pct", caps.max_daily_loss_limit_pct),
        ("weekly_loss_limit_pct", caps.max_weekly_loss_limit_pct),
        ("max_drawdown_pct", caps.max_drawdown_pct),
        ("max_trades_per_day", caps.max_trades_per_day),
        ("max_consecutive_losses", caps.max_consecutive_losses),
        ("max_spread_pips", caps.max_spread_pips),
        ("max_slippage_pips", caps.max_slippage_pips),
        ("max_stop_loss_pips", caps.max_stop_loss_pips),
    )
    for field, ceiling in ceilings:
        effective = _cap(effective, field, ceiling, changes)
    if (
        effective.sizing_mode is SizingMode.FIXED_LOTS
        and effective.sizing_value > effective.max_lots
    ):
        requested = effective.sizing_value
        effective = replace(effective, sizing_value=effective.max_lots)
        changes.append(ClampedField("sizing_value", requested, effective.max_lots))
    floors: tuple[tuple[str, Any], ...] = (
        ("min_free_margin_pct", caps.min_free_margin_pct),
        ("margin_level_floor_pct", caps.margin_level_floor_pct),
        ("min_stop_loss_pips", caps.min_stop_loss_pips),
    )
    for field, floor in floors:
        effective = _floor(effective, field, floor, changes)
    if effective.max_total_open_risk_pct < effective.max_risk_per_trade_pct:
        requested = effective.max_total_open_risk_pct
        effective = replace(
            effective,
            max_total_open_risk_pct=effective.max_risk_per_trade_pct,
        )
        changes.append(
            ClampedField(
                "max_total_open_risk_pct",
                requested,
                effective.max_total_open_risk_pct,
            )
        )
    return ClampResult(effective, tuple(changes))


def _cap(
    profile: RiskProfile,
    field: str,
    ceiling: Any,
    changes: list[ClampedField],
) -> RiskProfile:
    requested = getattr(profile, field)
    if requested <= ceiling:
        return profile
    changes.append(ClampedField(field, requested, ceiling))
    return replace(profile, **{field: ceiling})


def _floor(
    profile: RiskProfile,
    field: str,
    floor: Any,
    changes: list[ClampedField],
) -> RiskProfile:
    requested = getattr(profile, field)
    if requested >= floor:
        return profile
    changes.append(ClampedField(field, requested, floor))
    return replace(profile, **{field: floor})


_DECIMAL_FIELDS = (
    "sizing_value",
    "max_risk_per_trade_pct",
    "max_total_open_risk_pct",
    "max_lots",
    "daily_loss_limit_pct",
    "weekly_loss_limit_pct",
    "max_drawdown_pct",
    "max_spread_pips",
    "max_slippage_pips",
    "min_free_margin_pct",
    "margin_level_floor_pct",
    "min_stop_loss_pips",
    "max_stop_loss_pips",
)


def _symbols(values: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(sorted({str(value).strip().upper() for value in values if str(value).strip()}))


def _positive(profile: RiskProfile, field: str) -> None:
    if Decimal(getattr(profile, field)) <= 0:
        raise RiskProfileError(field, "must be positive")


def _percent(profile: RiskProfile, field: str) -> None:
    if Decimal(getattr(profile, field)) > 100:
        raise RiskProfileError(field, "must be at most 100")


__all__ = [
    "ClampResult",
    "ClampedField",
    "Direction",
    "LossAction",
    "RiskCaps",
    "RiskProfile",
    "RiskProfileError",
    "SizingMode",
]
