"""Independent Risk Guard between strategy intents and execution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from smart_engine.intents import Intent, Open
from smart_engine.sizing import margin_required, round_lot_down, size_position
from smart_engine.types import Side, SymbolSpec

from smart_risk.limits import RiskAction, RiskReason, pip_distance
from smart_risk.profile import RiskCaps, RiskProfile


@dataclass(frozen=True, slots=True)
class RiskState:
    balance: Decimal = Decimal("10000")
    equity: Decimal = Decimal("10000")
    peak_equity: Decimal = Decimal("10000")
    free_margin: Decimal = Decimal("10000")
    margin_level_pct: Decimal = Decimal("500")
    open_risk_pct: Decimal = Decimal("0")
    open_positions: int = 0
    positions_by_symbol: Mapping[str, int] = field(default_factory=dict)
    daily_pnl: Decimal = Decimal("0")
    weekly_pnl: Decimal = Decimal("0")
    trades_today: int = 0
    consecutive_losses: int = 0
    spread_pips: Decimal = Decimal("0")
    slippage_pips: Decimal = Decimal("0")
    friday_late: bool = False
    weekend: bool = False


@dataclass(frozen=True, slots=True)
class RiskDecision:
    action: RiskAction
    reason: RiskReason
    quantity: Decimal | None = None
    risk_pct: Decimal = Decimal("0")
    risk_amount: Decimal = Decimal("0")

    @property
    def accepted(self) -> bool:
        return self.action is not RiskAction.REJECT


class RiskGuard:
    def __init__(self, profile: RiskProfile, caps: RiskCaps | None = None) -> None:
        result = profile.clamped(caps or RiskCaps())
        self.profile = result.profile
        self.clamped = result.clamped

    def check(
        self,
        intent: Intent,
        spec: SymbolSpec,
        state: RiskState,
        *,
        price: Decimal,
    ) -> RiskDecision:
        if not isinstance(intent, Open):
            return RiskDecision(RiskAction.ACCEPT, RiskReason.OK)
        reason = self._gate(intent, spec, state, price)
        if reason is not None:
            return RiskDecision(RiskAction.REJECT, reason)

        distance = abs(price - intent.stop_loss) if intent.stop_loss is not None else None
        lots, reason = self._size(intent, spec, state, price, distance)
        if lots is None:
            return RiskDecision(RiskAction.REJECT, reason or RiskReason.BELOW_MIN_LOT)

        requested = intent.quantity
        changed = lots != requested
        if distance is None:
            if margin_required(spec, lots, price) > state.free_margin:
                return RiskDecision(RiskAction.REJECT, RiskReason.FREE_MARGIN)
            action = RiskAction.MODIFY if changed else RiskAction.ACCEPT
            return RiskDecision(
                action,
                RiskReason.LOT_LIMIT if changed else RiskReason.OK,
                lots,
            )
        risk_amount, risk_pct = _risk(lots, distance, spec, state.equity)
        if risk_pct > self.profile.max_risk_per_trade_pct:
            capped = _lots_for_risk(
                self.profile.max_risk_per_trade_pct, distance, spec, state.equity
            )
            if capped is None:
                return RiskDecision(RiskAction.REJECT, RiskReason.BELOW_MIN_LOT)
            lots = min(lots, capped)
            changed = True
            reason = RiskReason.RISK_PER_TRADE
        remaining = self.profile.max_total_open_risk_pct - state.open_risk_pct
        if remaining <= 0:
            return RiskDecision(RiskAction.REJECT, RiskReason.TOTAL_RISK)
        risk_amount, risk_pct = _risk(lots, distance, spec, state.equity)
        if risk_pct > remaining:
            capped = _lots_for_risk(remaining, distance, spec, state.equity)
            if capped is None:
                return RiskDecision(RiskAction.REJECT, RiskReason.BELOW_MIN_LOT)
            lots = min(lots, capped)
            changed = True
            reason = RiskReason.TOTAL_RISK
        if lots != intent.quantity and reason is None:
            reason = RiskReason.LOT_LIMIT
        if lots is not None and margin_required(spec, lots, price) > state.free_margin:
            return RiskDecision(RiskAction.REJECT, RiskReason.FREE_MARGIN)

        risk_amount, risk_pct = _risk(lots, distance, spec, state.equity)
        if not changed:
            return RiskDecision(RiskAction.ACCEPT, RiskReason.OK, lots, risk_pct, risk_amount)
        return RiskDecision(
            RiskAction.MODIFY,
            reason or RiskReason.LOT_LIMIT,
            lots,
            risk_pct,
            risk_amount,
        )

    def _gate(
        self,
        intent: Open,
        spec: SymbolSpec,
        state: RiskState,
        price: Decimal,
    ) -> RiskReason | None:
        profile = self.profile
        symbol = intent.symbol.upper()
        if symbol in profile.blocked_symbols:
            return RiskReason.SYMBOL_BLOCKED
        if profile.allowed_symbols and symbol not in profile.allowed_symbols:
            return RiskReason.SYMBOL_NOT_ALLOWED
        if profile.allowed_direction.value == "long" and intent.side is Side.SELL:
            return RiskReason.DIRECTION_NOT_ALLOWED
        if profile.allowed_direction.value == "short" and intent.side is Side.BUY:
            return RiskReason.DIRECTION_NOT_ALLOWED
        if state.weekend and profile.weekend_flat:
            return RiskReason.WEEKEND_FLAT
        if state.friday_late and profile.friday_flat:
            return RiskReason.FRIDAY_FLAT
        if intent.stop_loss is None:
            return RiskReason.STOP_REQUIRED if profile.require_stop_loss else None
        if intent.stop_loss == price:
            return RiskReason.STOP_TOO_TIGHT
        pips = pip_distance(price, intent.stop_loss, spec)
        if pips < profile.min_stop_loss_pips:
            return RiskReason.STOP_TOO_TIGHT
        if pips > profile.max_stop_loss_pips:
            return RiskReason.STOP_TOO_WIDE
        if state.spread_pips > profile.max_spread_pips:
            return RiskReason.SPREAD_TOO_HIGH
        if state.slippage_pips > profile.max_slippage_pips:
            return RiskReason.SLIPPAGE_TOO_HIGH
        if state.open_positions >= profile.max_positions:
            return RiskReason.POSITION_LIMIT
        if state.positions_by_symbol.get(symbol, 0) >= profile.max_positions_per_symbol:
            return RiskReason.SYMBOL_POSITION_LIMIT
        if _loss_pct(state.daily_pnl, state.balance) >= profile.daily_loss_limit_pct:
            return RiskReason.DAILY_LOSS
        if _loss_pct(state.weekly_pnl, state.balance) >= profile.weekly_loss_limit_pct:
            return RiskReason.WEEKLY_LOSS
        if state.peak_equity > 0:
            drawdown = (state.peak_equity - state.equity) / state.peak_equity * Decimal(100)
            if drawdown >= profile.max_drawdown_pct:
                return RiskReason.DRAWDOWN
        if state.trades_today >= profile.max_trades_per_day:
            return RiskReason.TRADES_PER_DAY
        if state.consecutive_losses >= profile.max_consecutive_losses:
            return RiskReason.CONSECUTIVE_LOSSES
        if state.margin_level_pct < profile.margin_level_floor_pct:
            return RiskReason.MARGIN_LEVEL
        return None

    def _size(
        self,
        intent: Open,
        spec: SymbolSpec,
        state: RiskState,
        price: Decimal,
        distance: Decimal | None,
    ) -> tuple[Decimal | None, RiskReason | None]:
        profile = self.profile
        if profile.sizing_mode.value == "fixed_lots":
            lots = round_lot_down(profile.sizing_value, spec)
            return lots, None if lots is not None else RiskReason.BELOW_MIN_LOT
        if distance is None:
            return None, RiskReason.STOP_REQUIRED
        if profile.sizing_mode.value == "risk_percent":
            result = size_position(
                spec,
                equity=state.equity,
                free_margin=state.free_margin,
                risk_percent=profile.sizing_value,
                stop_distance=distance,
                price=price,
            )
            if result.lots is None:
                reason = (
                    RiskReason.FREE_MARGIN
                    if result.reason == "insufficient_margin"
                    else RiskReason.BELOW_MIN_LOT
                )
                return None, reason
            lots = result.lots
        else:
            raw = profile.sizing_value / (distance * spec.contract_size)
            lots = round_lot_down(raw, spec)
            if lots is None:
                return None, RiskReason.BELOW_MIN_LOT
        if lots > profile.max_lots:
            lots = round_lot_down(profile.max_lots, spec)
            if lots is None:
                return None, RiskReason.BELOW_MIN_LOT
        if margin_required(spec, lots, price) > state.free_margin:
            return None, RiskReason.FREE_MARGIN
        return lots, RiskReason.LOT_LIMIT if intent.quantity != lots else None


def _risk(
    lots: Decimal,
    distance: Decimal | None,
    spec: SymbolSpec,
    equity: Decimal,
) -> tuple[Decimal, Decimal]:
    if distance is None or equity <= 0:
        return Decimal("0"), Decimal("0")
    amount = lots * distance * spec.contract_size
    return amount, amount / equity * Decimal(100)


def _lots_for_risk(
    risk_pct: Decimal,
    distance: Decimal,
    spec: SymbolSpec,
    equity: Decimal,
) -> Decimal | None:
    raw = (equity * risk_pct / Decimal(100)) / (distance * spec.contract_size)
    return round_lot_down(raw, spec)


def _loss_pct(pnl: Decimal, balance: Decimal) -> Decimal:
    if balance <= 0 or pnl >= 0:
        return Decimal("0")
    return -pnl / balance * Decimal(100)
