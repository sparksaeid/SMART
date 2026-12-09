"""Paper trading runtime: pull closed candles, gate intents and persist the result."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from smart_engine.sessions import SessionConfig, SessionGate, session_preset
from smart_engine.types import Candle, SymbolSpec
from smart_engine.types import Timeframe as EngineTimeframe
from smart_marketdata.provider import MarketDataProvider
from smart_marketdata.specs import paper_spec
from smart_marketdata.types import SymbolSpec as MarketSymbolSpec
from smart_marketdata.types import Timeframe as MarketTimeframe
from smart_news.gate import NewsGate, NewsSettings
from smart_news.normalize import Impact, NewsEvent
from smart_risk import CompositeEntryGate, RiskCaps, RiskGuard, context_state
from smart_risk.profile import RiskProfile
from smart_strategy_sdk import Strategy
from smart_strategy_sdk.loader import load_strategy
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from smart_worker.jobs.repository import sync_database_url
from smart_worker.paper.recorder import PaperRecorder
from smart_worker.paper.runner import PaperRunner
from smart_worker.paper.state import DatabasePaperStateStore, PaperLease


@dataclass(frozen=True, slots=True)
class PaperInstance:
    id: UUID
    user_id: UUID
    name: str
    params: dict[str, Any]
    symbols: list[str]
    timeframe: str
    virtual_balance: Decimal
    paper_status: str
    paper_state: dict[str, Any]
    risk_profile: dict[str, Any]
    session_config: dict[str, Any]
    news_config: dict[str, Any]
    strategy_key: str
    version: str
    content_hash: str


class PaperRuntime:
    def __init__(
        self,
        *,
        database_url: str,
        strategies_root: str | Path,
        provider: MarketDataProvider,
        owner: str,
        engine: Engine | None = None,
    ) -> None:
        self._engine = engine or create_engine(sync_database_url(database_url), pool_pre_ping=True)
        self._strategies_root = Path(strategies_root)
        self._provider = provider
        self._owner = owner
        self._store = DatabasePaperStateStore(database_url, engine=self._engine)
        self._recorder = PaperRecorder(database_url, engine=self._engine)

    def close(self) -> None:
        self._engine.dispose()

    def due(self, limit: int = 20) -> list[UUID]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT id FROM strategy_instances WHERE mode = 'paper' "
                    "AND paper_status IN ('running', 'paused') ORDER BY updated_at LIMIT :limit"
                ),
                {"limit": limit},
            ).all()
        return [row.id for row in rows]

    async def tick(self, instance_id: UUID, *, now: datetime | None = None) -> None:
        moment = now or datetime.now(UTC)
        instance = self._load(instance_id)
        if instance is None:
            return
        lease = PaperLease(self._store, instance_id, self._owner, ttl_seconds=60)
        if not lease.acquire():
            return
        try:
            state = self._store.load(instance_id) or {}
            if self._flatten_requested(state):
                self._flatten(instance, state, moment)
                return
            if instance.paper_status != "running":
                return
            await self._run(instance, state, moment)
        finally:
            lease.release()

    async def run_due(self, limit: int = 20) -> int:
        processed = 0
        for instance_id in self.due(limit):
            await self.tick(instance_id)
            processed += 1
        return processed

    async def _run(
        self,
        instance: PaperInstance,
        state: dict[str, Any],
        now: datetime,
    ) -> None:
        symbol = instance.symbols[0]
        market_timeframe = MarketTimeframe(instance.timeframe)
        spec = _engine_spec(paper_spec(symbol))
        strategy = self._strategy(instance)
        gate = self._gate(instance, spec, now)
        runner = PaperRunner(
            symbol=symbol,
            timeframe=market_timeframe,
            spec=spec,
            strategy=strategy,
            initial_balance=instance.virtual_balance,
            entry_gate=gate,
        )
        checkpoint = state.get("checkpoint")
        if isinstance(checkpoint, dict):
            runner.restore(checkpoint)
        last = runner.last_bar_open
        start = last + market_timeframe.duration if last is not None else now - timedelta(days=2)
        candles = await self._provider.get_candles(
            symbol,
            market_timeframe,
            start,
            now,
        )
        last_price = _last_price(state) or Decimal("0")
        for candle in candles:
            if candle.close_time > now:
                break
            result = runner.step(_engine_candle(candle))
            self._recorder.record(
                instance_id=instance.id,
                user_id=instance.user_id,
                result=result,
                spec=spec,
            )
            last_price = candle.close
        state["checkpoint"] = runner.export_checkpoint()
        state["last_price"] = str(last_price)
        state["last_tick_at"] = now.isoformat()
        self._store.save(instance.id, state, self._owner)

    def _flatten(
        self,
        instance: PaperInstance,
        state: dict[str, Any],
        now: datetime,
    ) -> None:
        spec = _engine_spec(paper_spec(instance.symbols[0]))
        price = _last_price(state)
        closed = 0
        if price is not None:
            closed = self._recorder.flatten(
                instance_id=instance.id,
                user_id=instance.user_id,
                price=price,
                at=now,
                spec=spec,
            )
        state["emergency_stop"] = {
            **(state.get("emergency_stop") or {}),
            "flatten_requested": False,
            "flattened_at": now.isoformat(),
            "closed": closed,
        }
        if price is not None:
            state["last_price"] = str(price)
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE strategy_instances SET paper_status = 'stopped', "
                    "paper_run_since = NULL, paper_state = CAST(:state AS jsonb), "
                    "updated_at = now() WHERE id = :id"
                ),
                {"id": instance.id, "state": json.dumps(state)},
            )
            connection.execute(
                text(
                    "INSERT INTO paper_events (id, user_id, instance_id, type, payload, "
                    "created_at, updated_at) VALUES (gen_random_uuid(), :user_id, :instance_id, "
                    "'stopped', CAST(:payload AS jsonb), now(), now())"
                ),
                {
                    "user_id": instance.user_id,
                    "instance_id": instance.id,
                    "payload": json.dumps({"flattened": closed, "at": now.isoformat()}),
                },
            )

    def _strategy(self, instance: PaperInstance) -> Strategy:
        directory = (
            self._strategies_root / instance.strategy_key / f"v{instance.version.replace('.', '_')}"
        )
        loaded = load_strategy(directory)
        if loaded.manifest.content_hash != instance.content_hash:
            raise RuntimeError("strategy content hash does not match the catalog")
        params = loaded.strategy.Params(**instance.params)
        return loaded.strategy(params)

    def _gate(self, instance: PaperInstance, spec: SymbolSpec, now: datetime) -> CompositeEntryGate:
        profile = (
            RiskProfile.from_dict(instance.risk_profile) if instance.risk_profile else RiskProfile()
        )
        caps = self._caps()
        session = (
            SessionConfig.from_dict(instance.session_config)
            if instance.session_config
            else session_preset("london")
        )
        news_settings = (
            NewsSettings.from_dict(instance.news_config) if instance.news_config else NewsSettings()
        )
        events = self._news(now)
        return CompositeEntryGate(
            risk=RiskGuard(profile, caps),
            spec=spec,
            state=context_state,
            sessions=SessionGate(session),
            news=NewsGate(events, history_available=bool(events)),
            news_settings=news_settings,
        )

    def _caps(self) -> RiskCaps:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT risk_max_risk_percent, risk_max_total_open_percent, "
                        "risk_max_daily_loss_percent FROM platform_flags WHERE id = 1"
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return RiskCaps()
        return RiskCaps(
            max_risk_per_trade_pct=Decimal(str(row["risk_max_risk_percent"])),
            max_total_open_risk_pct=Decimal(str(row["risk_max_total_open_percent"])),
            max_daily_loss_limit_pct=Decimal(str(row["risk_max_daily_loss_percent"])),
        )

    def _news(self, now: datetime) -> tuple[NewsEvent, ...]:
        with self._engine.connect() as connection:
            rows = (
                connection.execute(
                    text(
                        "SELECT event_id, time_utc, currency, impact, title, forecast, "
                        "previous, actual FROM news_events "
                        "WHERE time_utc BETWEEN :start AND :end ORDER BY time_utc"
                    ),
                    {
                        "start": now - timedelta(days=1),
                        "end": now + timedelta(days=1),
                    },
                )
                .mappings()
                .all()
            )
        return tuple(
            NewsEvent(
                event_id=str(row["event_id"]),
                time_utc=row["time_utc"],
                currency=str(row["currency"]),
                impact=cast(Impact, str(row["impact"]).lower()),
                title=str(row["title"]),
                forecast=row["forecast"],
                previous=row["previous"],
                actual=row["actual"],
            )
            for row in rows
        )

    def _load(self, instance_id: UUID) -> PaperInstance | None:
        with self._engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT si.id, si.user_id, si.name, si.params, si.symbols, si.timeframe, "
                        "si.virtual_balance, si.paper_status, si.paper_state, si.risk_profile, "
                        "si.session_config, si.news_config, s.key, sv.version, sv.content_hash "
                        "FROM strategy_instances si "
                        "JOIN strategy_versions sv ON sv.id = si.strategy_version_id "
                        "JOIN strategies s ON s.id = sv.strategy_id "
                        "WHERE si.id = :id AND si.mode = 'paper' "
                        "AND si.paper_status IN ('running', 'paused')"
                    ),
                    {"id": instance_id},
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return PaperInstance(
            id=row["id"],
            user_id=row["user_id"],
            name=str(row["name"]),
            params=dict(row["params"] or {}),
            symbols=list(row["symbols"] or []),
            timeframe=str(row["timeframe"]),
            virtual_balance=Decimal(str(row["virtual_balance"])),
            paper_status=str(row["paper_status"]),
            paper_state=dict(row["paper_state"] or {}),
            risk_profile=dict(row["risk_profile"] or {}),
            session_config=dict(row["session_config"] or {}),
            news_config=dict(row["news_config"] or {}),
            strategy_key=str(row["key"]),
            version=str(row["version"]),
            content_hash=str(row["content_hash"]),
        )

    @staticmethod
    def _flatten_requested(state: dict[str, Any]) -> bool:
        emergency = state.get("emergency_stop")
        return isinstance(emergency, dict) and bool(emergency.get("flatten_requested"))


def _engine_spec(spec: MarketSymbolSpec) -> SymbolSpec:
    return SymbolSpec(
        symbol=spec.symbol,
        digits=spec.digits,
        point=spec.point,
        contract_size=spec.contract_size,
        min_lot=spec.min_lot,
        max_lot=spec.max_lot,
        lot_step=spec.lot_step,
        margin_rate=spec.margin_rate,
        currency=spec.currency,
        commission_per_lot=spec.commission_per_lot,
        swap_long=spec.swap_long,
        swap_short=spec.swap_short,
    )


def _engine_candle(candle: Any) -> Candle:
    return Candle(
        symbol=candle.symbol,
        timeframe=EngineTimeframe(candle.timeframe.value),
        open_time=candle.open_time,
        open=candle.open,
        high=candle.high,
        low=candle.low,
        close=candle.close,
        tick_volume=candle.tick_volume,
        spread=candle.spread,
    )


def _last_price(state: dict[str, Any]) -> Decimal | None:
    value = state.get("last_price")
    if value is not None:
        return Decimal(str(value))
    checkpoint = state.get("checkpoint")
    if isinstance(checkpoint, dict):
        bars = checkpoint.get("bars")
        if isinstance(bars, list) and bars:
            last = bars[-1]
            if isinstance(last, dict) and last.get("close") is not None:
                return Decimal(str(last["close"]))
    return None
