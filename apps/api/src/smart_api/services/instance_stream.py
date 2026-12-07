"""Build the latest tenant-scoped paper instance snapshot from persisted state."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from smart_api.models.paper import EquityPoint, PaperEvent
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.trade import Trade
from smart_api.schemas.instance_stream import (
    InstanceDecisionOut,
    InstancePositionOut,
    InstanceUpdate,
)
from smart_api.services.paper import event_message

Language = Literal["fa", "en"]
DECISION_LIMIT = 10


async def snapshot(
    factory: async_sessionmaker[AsyncSession],
    instance_id: UUID,
    user_id: UUID,
    language: Language,
) -> InstanceUpdate | None:
    async with factory() as session:
        instance = await session.scalar(
            select(StrategyInstance).where(
                StrategyInstance.id == instance_id,
                StrategyInstance.user_id == user_id,
            )
        )
        if instance is None:
            return None
        trades = (
            await session.scalars(
                select(Trade)
                .where(
                    Trade.instance_id == instance_id,
                    Trade.user_id == user_id,
                    Trade.close_time.is_(None),
                )
                .order_by(Trade.open_time)
            )
        ).all()
        point = await session.scalar(
            select(EquityPoint)
            .where(
                EquityPoint.instance_id == instance_id,
                EquityPoint.user_id == user_id,
                EquityPoint.source == "paper",
            )
            .order_by(EquityPoint.recorded_at.desc())
            .limit(1)
        )
        events = (
            await session.scalars(
                select(PaperEvent)
                .where(
                    PaperEvent.instance_id == instance_id,
                    PaperEvent.user_id == user_id,
                )
                .order_by(PaperEvent.created_at.desc())
                .limit(DECISION_LIMIT)
            )
        ).all()

    return InstanceUpdate(
        id=instance.id,
        mode=instance.mode,
        status=instance.status,
        paper_status=instance.paper_status,
        virtual_balance=instance.virtual_balance,
        balance=point.balance if point is not None else instance.virtual_balance,
        equity=point.equity if point is not None else instance.virtual_balance,
        positions=[
            InstancePositionOut(
                symbol=trade.symbol,
                side=trade.side,
                volume=trade.volume,
                open_price=trade.open_price,
                open_time=trade.open_time,
            )
            for trade in trades
        ],
        decisions=[
            InstanceDecisionOut(
                id=event.id,
                type=event.type,
                message=event_message(event, language),
                created_at=event.created_at,
            )
            for event in events
        ],
        as_of=datetime.now(UTC),
    )
