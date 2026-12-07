"""Compose session, news and Risk Guard checks as one engine entry gate."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

from smart_engine.context import Context
from smart_engine.gates import GateDecision
from smart_engine.intents import Open
from smart_engine.sessions import SessionGate
from smart_engine.types import SymbolSpec
from smart_news.gate import NewsGate, NewsSettings

from smart_risk.guard import RiskGuard, RiskState
from smart_risk.limits import RiskAction


class CompositeEntryGate:
    def __init__(
        self,
        *,
        risk: RiskGuard | None = None,
        spec: SymbolSpec | None = None,
        state: Callable[[Context], RiskState] | None = None,
        sessions: SessionGate | None = None,
        news: NewsGate | None = None,
        news_settings: NewsSettings | None = None,
    ) -> None:
        if risk is not None and (spec is None or state is None):
            raise ValueError("risk gating needs a symbol spec and a risk state provider")
        self._risk = risk
        self._spec = spec
        self._state = state
        self._sessions = sessions
        self._news = news
        self._news_settings = news_settings or NewsSettings()

    def evaluate(self, intent: Open, context: Context) -> GateDecision:
        if self._sessions is not None:
            state = self._sessions.evaluate(context.now)
            if not state.is_open:
                return GateDecision(False, "session_closed")
        if self._news is not None:
            news = self._news.evaluate(context.now, self._news_settings)
            if news.blocked:
                return GateDecision(False, "news_window")
        if self._risk is not None and self._spec is not None and self._state is not None:
            decision = self._risk.check(
                intent,
                self._spec,
                self._state(context),
                price=context.bar(0).close,
            )
            if decision.action is RiskAction.REJECT:
                return GateDecision(False, decision.reason.value)
            if decision.quantity is not None:
                return GateDecision(
                    True,
                    decision.reason.value,
                    decision.quantity,
                )
            return GateDecision(True, decision.reason.value)
        return GateDecision(True)


def context_state(context: Context) -> RiskState:
    """Conservative single-symbol state from the engine context."""
    account = context.account
    return RiskState(
        balance=account.balance,
        equity=account.equity,
        peak_equity=max(account.equity, account.balance),
        free_margin=account.free_margin,
        margin_level_pct=(
            account.equity / account.margin_used * Decimal(100)
            if account.margin_used > 0
            else Decimal("9999")
        ),
        open_positions=1 if context.position is not None else 0,
        positions_by_symbol={context.symbol: 1} if context.position is not None else {},
    )


def with_quantity(intent: Open, decision: GateDecision) -> Open:
    if decision.quantity is None:
        return intent
    return replace(intent, quantity=decision.quantity)
