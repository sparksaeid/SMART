"""Map MetaTrader5 records to the broker gateway types."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from smart_marketdata.types import Candle, Quote, SymbolSpec, Timeframe

from smart_brokers.errors import InvalidRequest
from smart_brokers.types import (
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
    BrokerSide,
    DealEntry,
    DealSource,
)

SMART_MAGIC = 26_000
DEFAULT_MARGIN_RATE = Decimal("0.01")


def decimal_from_mt5(value: float | int) -> Decimal:
    return Decimal(str(value))


def utc_from_seconds(seconds: float, *, server_utc_offset: timedelta = timedelta(0)) -> datetime:
    """Convert a broker server timestamp to UTC (server clock ahead by offset)."""
    return datetime.fromtimestamp(seconds, UTC) - server_utc_offset


def map_candle(
    item: Any,
    *,
    symbol: str,
    timeframe: Timeframe,
    server_utc_offset: timedelta = timedelta(0),
) -> Candle:
    return Candle(
        symbol=symbol,
        timeframe=timeframe,
        open_time=utc_from_seconds(float(item.time), server_utc_offset=server_utc_offset),
        open=decimal_from_mt5(item.open),
        high=decimal_from_mt5(item.high),
        low=decimal_from_mt5(item.low),
        close=decimal_from_mt5(item.close),
        tick_volume=int(getattr(item, "tick_volume", 0)),
        spread=decimal_from_mt5(item.spread) if getattr(item, "spread", None) else None,
    )


def map_account(info: Any, *, as_of: datetime) -> BrokerAccountInfo:
    return BrokerAccountInfo(
        login=int(info.login),
        server=str(info.server),
        currency=str(info.currency),
        balance=decimal_from_mt5(info.balance),
        equity=decimal_from_mt5(info.equity),
        margin_used=decimal_from_mt5(info.margin),
        free_margin=decimal_from_mt5(info.margin_free),
        leverage=int(info.leverage),
        trade_allowed=bool(info.trade_allowed),
        as_of=as_of,
    )


def map_position(
    item: Any,
    *,
    symbol: str,
    server_utc_offset: timedelta = timedelta(0),
) -> BrokerPosition:
    stop_loss = decimal_from_mt5(item.sl)
    take_profit = decimal_from_mt5(item.tp)
    return BrokerPosition(
        position_id=str(item.ticket),
        symbol=symbol,
        side=BrokerSide.BUY if int(item.type) == 0 else BrokerSide.SELL,
        volume=decimal_from_mt5(item.volume),
        open_price=decimal_from_mt5(item.price_open),
        current_price=decimal_from_mt5(item.price_current),
        floating_pnl=decimal_from_mt5(item.profit),
        opened_at=utc_from_seconds(float(item.time), server_utc_offset=server_utc_offset),
        stop_loss=stop_loss if stop_loss > 0 else None,
        take_profit=take_profit if take_profit > 0 else None,
    )


def map_deal(
    item: Any,
    *,
    symbol: str,
    smart_magic: int = SMART_MAGIC,
    server_utc_offset: timedelta = timedelta(0),
) -> BrokerDeal:
    entry = {
        0: DealEntry.IN,
        1: DealEntry.OUT,
        2: DealEntry.INOUT,
    }.get(int(item.entry), DealEntry.OUT)
    magic = int(item.magic)
    if smart_magic and magic == smart_magic:
        source = DealSource.SMART
    elif magic == 0:
        source = DealSource.MANUAL
    else:
        source = DealSource.UNKNOWN
    return BrokerDeal(
        deal_id=str(item.ticket),
        position_id=str(item.position_id),
        symbol=symbol,
        side=BrokerSide.BUY if int(item.type) == 0 else BrokerSide.SELL,
        entry=entry,
        volume=decimal_from_mt5(item.volume),
        price=decimal_from_mt5(item.price),
        profit=decimal_from_mt5(item.profit),
        closed_at=utc_from_seconds(float(item.time), server_utc_offset=server_utc_offset),
        commission=decimal_from_mt5(item.commission),
        swap=decimal_from_mt5(item.swap),
        source=source,
    )


def map_symbol_spec(
    info: Any,
    *,
    symbol: str,
    leverage: int = 100,
    price: Decimal | None = None,
) -> SymbolSpec:
    raw_contract = getattr(info, "trade_contract_size", None)
    if raw_contract is None:
        raw_contract = getattr(info, "contract_size", 0)
    contract_value: Any = raw_contract if raw_contract is not None else 0
    contract_size = decimal_from_mt5(contract_value)
    margin_initial = decimal_from_mt5(getattr(info, "margin_initial", 0) or 0)
    if margin_initial > 0 and price is not None and price > 0:
        margin_rate = margin_initial / (price * contract_size)
    elif leverage > 0:
        margin_rate = Decimal(1) / Decimal(leverage)
    else:
        margin_rate = DEFAULT_MARGIN_RATE
    if margin_rate <= 0 or margin_rate > 1:
        margin_rate = DEFAULT_MARGIN_RATE
    currency = str(getattr(info, "currency_profit", "USD"))
    if len(currency) != 3:
        currency = "USD"
    return SymbolSpec(
        symbol=symbol,
        digits=int(info.digits),
        point=decimal_from_mt5(info.point),
        contract_size=contract_size,
        min_lot=decimal_from_mt5(info.volume_min),
        max_lot=decimal_from_mt5(info.volume_max),
        lot_step=decimal_from_mt5(info.volume_step),
        margin_rate=margin_rate,
        currency=currency,
    )


def map_quote(
    item: Any,
    *,
    symbol: str,
    server_utc_offset: timedelta = timedelta(0),
) -> Quote:
    bid = decimal_from_mt5(item.bid)
    ask = decimal_from_mt5(item.ask)
    if bid <= 0 or ask <= 0:
        raise InvalidRequest(f"no quote for {symbol}")
    time_msc = int(getattr(item, "time_msc", 0) or 0)
    seconds = time_msc / 1000 if time_msc > 0 else float(item.time)
    return Quote(
        symbol=symbol,
        bid=bid,
        ask=ask,
        time=utc_from_seconds(seconds, server_utc_offset=server_utc_offset),
    )
