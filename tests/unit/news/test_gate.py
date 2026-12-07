"""News protection windows, coverage flags and currency derivation."""

from __future__ import annotations

from datetime import UTC, datetime

from smart_news.gate import NewsGate, NewsSettings, currencies_for_symbols
from smart_news.normalize import NewsEvent

NOW = datetime(2026, 12, 8, 13, 30, tzinfo=UTC)


def event(
    currency: str = "USD",
    impact: str = "high",
    hour: int = 13,
    minute: int = 30,
) -> NewsEvent:
    return NewsEvent(
        event_id=f"{currency}-{impact}-{hour}-{minute}",
        time_utc=datetime(2026, 12, 8, hour, minute, tzinfo=UTC),
        currency=currency,
        impact=impact,  # type: ignore[arg-type]
        title="CPI",
    )


def test_high_impact_window_blocks_before_and_after() -> None:
    gate = NewsGate([event()])
    settings = NewsSettings(minutes_before=30, minutes_after=30)

    assert gate.evaluate(datetime(2026, 12, 8, 13, 0, tzinfo=UTC), settings).blocked is True
    assert gate.evaluate(datetime(2026, 12, 8, 13, 10, tzinfo=UTC), settings).blocked is True
    assert gate.evaluate(datetime(2026, 12, 8, 12, 59, tzinfo=UTC), settings).blocked is False
    assert gate.evaluate(datetime(2026, 12, 8, 14, 0, tzinfo=UTC), settings).blocked is False


def test_impact_currency_and_symbol_filters() -> None:
    gate = NewsGate([event(), event("JPY", "medium")])
    high_only = NewsSettings(impacts=frozenset({"high"}), symbols=("EURUSD",))
    state = gate.evaluate(NOW, high_only)
    assert state.blocked is True
    assert state.events == (event(),)

    eur_only = NewsSettings(impacts=frozenset({"high", "medium"}), symbols=("EURUSD",))
    assert gate.evaluate(NOW, eur_only).blocked is True
    medium = gate.evaluate(NOW, NewsSettings(impacts=frozenset({"medium"}), symbols=("USDJPY",)))
    assert medium.blocked is True
    no_currency = gate.evaluate(NOW, NewsSettings(symbols=("EURJPY",)))
    assert no_currency.blocked is False


def test_protection_flag_and_latest_block_end() -> None:
    gate = NewsGate([event(hour=13, minute=30), event(hour=13, minute=45)])
    state = gate.evaluate(NOW, NewsSettings(protect_open_positions=True))

    assert state.blocked is True
    assert state.protect_positions is True
    assert state.block_until == datetime(2026, 12, 8, 14, 15, tzinfo=UTC)
    assert state.next_event == event(hour=13, minute=45)


def test_disabled_and_missing_history_are_not_applied() -> None:
    gate = NewsGate([event()])

    assert gate.evaluate(NOW, NewsSettings(enabled=False)).applied is False
    assert gate.evaluate(NOW, NewsSettings(enabled=False)).blocked is False

    missing = NewsGate([event()], history_available=False)
    state = missing.evaluate(NOW, NewsSettings())
    assert state.applied is False
    assert state.blocked is False


def test_currency_derivation_from_symbols() -> None:
    assert currencies_for_symbols(["eurusd", "XAUUSD", "USDJPY"]) == {
        "EUR",
        "USD",
        "XAU",
        "JPY",
    }
    assert NewsSettings(symbols=("EURUSD",)).effective_currencies() == {"EUR", "USD"}
    assert NewsSettings(currencies=("gbp",), symbols=("EURUSD",)).effective_currencies() == {"GBP"}
