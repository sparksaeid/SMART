"""Deal history filtering, keyset pagination and CSV export."""

from __future__ import annotations

import base64
import csv
import io
from datetime import datetime
from typing import Protocol
from uuid import UUID

from smart_brokers.types import BrokerDeal, BrokerSide, DealSource

from smart_api.schemas.history import DealResponse, HistoryPage


class HistoryProvider(Protocol):
    async def read(
        self,
        account_id: UUID,
        start: datetime,
        end: datetime,
    ) -> list[BrokerDeal]: ...


class UnavailableHistoryProvider:
    async def read(
        self,
        account_id: UUID,
        start: datetime,
        end: datetime,
    ) -> list[BrokerDeal]:
        return []


def result_of(profit: float) -> str:
    if profit > 0:
        return "win"
    if profit < 0:
        return "loss"
    return "breakeven"


def filter_deals(
    deals: list[BrokerDeal],
    *,
    symbol: str | None = None,
    side: BrokerSide | None = None,
    result: str | None = None,
    source: DealSource | None = None,
) -> list[BrokerDeal]:
    filtered = deals
    if symbol:
        wanted = symbol.strip().upper()
        filtered = [deal for deal in filtered if deal.symbol == wanted]
    if side is not None:
        filtered = [deal for deal in filtered if deal.side is side]
    if source is not None:
        filtered = [deal for deal in filtered if deal.source is source]
    if result is not None:
        filtered = [deal for deal in filtered if result_of(float(deal.profit)) == result]
    return sorted(filtered, key=lambda deal: (deal.closed_at, deal.deal_id), reverse=True)


def encode_cursor(deal: BrokerDeal) -> str:
    raw = f"{deal.closed_at.isoformat()}|{deal.deal_id}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> tuple[datetime, str]:
    padded = value + "=" * (-len(value) % 4)
    raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    timestamp, deal_id = raw.split("|", 1)
    return datetime.fromisoformat(timestamp), deal_id


def page_deals(
    deals: list[BrokerDeal],
    *,
    cursor: str | None,
    limit: int,
) -> HistoryPage:
    if cursor:
        closed_at, deal_id = decode_cursor(cursor)
        deals = [deal for deal in deals if (deal.closed_at, deal.deal_id) < (closed_at, deal_id)]
    items = deals[:limit]
    next_cursor = encode_cursor(items[-1]) if len(deals) > limit and items else None
    return HistoryPage(
        items=[deal_response(deal) for deal in items],
        next_cursor=next_cursor,
    )


def deal_response(deal: BrokerDeal) -> DealResponse:
    return DealResponse(
        deal_id=deal.deal_id,
        position_id=deal.position_id,
        symbol=deal.symbol,
        side=deal.side.value,
        volume=deal.volume,
        price=deal.price,
        profit=deal.profit,
        commission=deal.commission,
        swap=deal.swap,
        entry=deal.entry.value,
        source=deal.source.value,
        result=result_of(float(deal.profit)),
        closed_at=deal.closed_at,
    )


def export_csv(deals: list[BrokerDeal]) -> bytes:
    output = io.StringIO()
    fields = [
        "deal_id",
        "position_id",
        "symbol",
        "side",
        "volume",
        "price",
        "profit",
        "commission",
        "swap",
        "entry",
        "source",
        "result",
        "closed_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for deal in deals:
        item = deal_response(deal)
        writer.writerow(
            {
                "deal_id": item.deal_id,
                "position_id": item.position_id,
                "symbol": item.symbol,
                "side": item.side,
                "volume": item.volume,
                "price": item.price,
                "profit": item.profit,
                "commission": item.commission,
                "swap": item.swap,
                "entry": item.entry,
                "source": item.source,
                "result": item.result,
                "closed_at": item.closed_at.isoformat(),
            }
        )
    return output.getvalue().encode("utf-8-sig")
