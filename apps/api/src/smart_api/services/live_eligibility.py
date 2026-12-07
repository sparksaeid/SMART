"""Live eligibility: actual paper running days, checklist and risk disclosure."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from smart_api.models.strategy_instance import StrategyInstance

CHECKLIST_VERSION = "1"
SECONDS_PER_DAY = Decimal(86400)
CHECKLIST: tuple[dict[str, str], ...] = (
    {
        "key": "loss",
        "en": "I understand that trading can lose the whole account.",
        "fa": "می‌دانم که معامله می‌تواند کل حساب را از بین ببرد.",
    },
    {
        "key": "not_profit",
        "en": "Past paper results do not guarantee future profit.",
        "fa": "نتایج گذشته حساب آزمایشی تضمینی برای سود آینده نیست.",
    },
    {
        "key": "small",
        "en": "I will start with a small real balance.",
        "fa": "با موجودی واقعی کوچک شروع می‌کنم.",
    },
    {
        "key": "monitor",
        "en": "I will monitor the instance and keep the kill-switch available.",
        "fa": "اجرا را زیر نظر نگه می‌دارم و کلید توقف اضطراری را در دسترس نگه می‌دارم.",
    },
)


@dataclass(frozen=True, slots=True)
class LiveEligibility:
    eligible: bool
    paper_days: float
    remaining_days: float
    missing_items: tuple[str, ...]
    checklist_version: str
    checklist_accepted: bool
    risk_disclosure_accepted: bool


def evaluate(
    instance: StrategyInstance,
    *,
    risk_disclosure_accepted: bool,
    min_paper_days: int,
    now: datetime | None = None,
) -> LiveEligibility:
    moment = now or datetime.now(UTC)
    seconds = Decimal(str(instance.paper_run_seconds or 0))
    if instance.paper_status == "running" and instance.paper_run_since is not None:
        since = instance.paper_run_since
        if since.tzinfo is None:
            since = since.replace(tzinfo=UTC)
        seconds += Decimal(str(max(0.0, (moment - since).total_seconds())))
    days = float((seconds / SECONDS_PER_DAY).quantize(Decimal("0.01")))
    checklist = (
        instance.live_checklist_version == CHECKLIST_VERSION
        and instance.live_checklist_accepted_at is not None
    )
    missing: list[str] = []
    if days < min_paper_days:
        missing.append("paper_days")
    if not checklist:
        missing.append("checklist")
    if not risk_disclosure_accepted:
        missing.append("risk_disclosure")
    return LiveEligibility(
        eligible=not missing,
        paper_days=days,
        remaining_days=max(0.0, round(min_paper_days - days, 2)),
        missing_items=tuple(missing),
        checklist_version=CHECKLIST_VERSION,
        checklist_accepted=checklist,
        risk_disclosure_accepted=risk_disclosure_accepted,
    )
