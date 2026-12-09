"""Per-instance economic-news gate shared by backtest, paper and live."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from smart_news.normalize import Impact, NewsEvent


@dataclass(frozen=True, slots=True)
class NewsSettings:
    enabled: bool = True
    impacts: frozenset[Impact] = frozenset({"high"})
    minutes_before: int = 30
    minutes_after: int = 30
    protect_open_positions: bool = False
    currencies: tuple[str, ...] = ()
    symbols: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.minutes_before < 0 or self.minutes_after < 0:
            raise ValueError("news minutes must not be negative")
        object.__setattr__(
            self,
            "impacts",
            frozenset(cast(Impact, impact.lower()) for impact in self.impacts),
        )
        object.__setattr__(
            self,
            "currencies",
            tuple(sorted({value.strip().upper() for value in self.currencies if value.strip()})),
        )
        object.__setattr__(
            self,
            "symbols",
            tuple(sorted({value.strip().upper() for value in self.symbols if value.strip()})),
        )

    def effective_currencies(self) -> frozenset[str]:
        if self.currencies:
            return frozenset(self.currencies)
        return currencies_for_symbols(self.symbols)

    def to_dict(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "impacts": sorted(self.impacts),
            "minutes_before": self.minutes_before,
            "minutes_after": self.minutes_after,
            "protect_open_positions": self.protect_open_positions,
            "currencies": list(self.currencies),
            "symbols": list(self.symbols),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NewsSettings:
        raw_impacts = data.get("impacts") or ["high"]
        return cls(
            enabled=bool(data.get("enabled", True)),
            impacts=frozenset(
                cast(Impact, str(value)) for value in cast(list[object], raw_impacts)
            ),
            minutes_before=int(data.get("minutes_before", 30)),
            minutes_after=int(data.get("minutes_after", 30)),
            protect_open_positions=bool(data.get("protect_open_positions", False)),
            currencies=tuple(
                str(value) for value in cast(list[object], data.get("currencies") or [])
            ),
            symbols=tuple(str(value) for value in cast(list[object], data.get("symbols") or [])),
        )


@dataclass(frozen=True, slots=True)
class NewsGateState:
    applied: bool
    blocked: bool
    protect_positions: bool
    events: tuple[NewsEvent, ...] = ()
    block_until: datetime | None = None
    next_event: NewsEvent | None = None


class NewsGate:
    def __init__(
        self,
        events: Iterable[NewsEvent],
        *,
        history_available: bool = True,
    ) -> None:
        self.events = tuple(sorted(events, key=lambda event: event.time_utc))
        self.history_available = history_available

    def evaluate(
        self,
        now: datetime,
        settings: NewsSettings,
    ) -> NewsGateState:
        moment = now.astimezone(UTC)
        upcoming = next(
            (event for event in self.events if event.time_utc > moment),
            None,
        )
        if not settings.enabled:
            return NewsGateState(False, False, False, next_event=upcoming)
        if not self.history_available:
            return NewsGateState(False, False, False, next_event=upcoming)
        currencies = settings.effective_currencies()
        affecting = tuple(
            event
            for event in self.events
            if event.impact in settings.impacts
            and (not currencies or event.currency in currencies)
            and _window_start(event, settings) <= moment < _window_end(event, settings)
        )
        if not affecting:
            return NewsGateState(True, False, False, next_event=upcoming)
        return NewsGateState(
            True,
            True,
            settings.protect_open_positions,
            affecting,
            max(_window_end(event, settings) for event in affecting),
            upcoming,
        )


def currencies_for_symbols(symbols: Iterable[str]) -> frozenset[str]:
    currencies: set[str] = set()
    for raw in symbols:
        symbol = raw.strip().upper()
        if len(symbol) == 3:
            currencies.add(symbol)
        elif len(symbol) >= 6:
            currencies.update({symbol[:3], symbol[3:6]})
    return frozenset(currencies)


def _window_start(event: NewsEvent, settings: NewsSettings) -> datetime:
    return event.time_utc - timedelta(minutes=settings.minutes_before)


def _window_end(event: NewsEvent, settings: NewsSettings) -> datetime:
    return event.time_utc + timedelta(minutes=settings.minutes_after)
