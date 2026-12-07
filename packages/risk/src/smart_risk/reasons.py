"""Localized, human-readable Risk Guard reason messages."""

from __future__ import annotations

from typing import Literal

from smart_risk.limits import RiskReason

Language = Literal["fa", "en"]

MESSAGES: dict[RiskReason, dict[str, str]] = {
    RiskReason.OK: {
        "en": "Risk check passed.",
        "fa": "بررسی ریسک تأیید شد.",
    },
    RiskReason.SYMBOL_NOT_ALLOWED: {
        "en": "{symbol} is not in the allowed symbols.",
        "fa": "{symbol} در نمادهای مجاز نیست.",
    },
    RiskReason.SYMBOL_BLOCKED: {
        "en": "{symbol} is blocked by your risk profile.",
        "fa": "{symbol} در پروفایل ریسک شما مسدود شده است.",
    },
    RiskReason.DIRECTION_NOT_ALLOWED: {
        "en": "This direction is disabled for the instance.",
        "fa": "این جهت معامله برای اجرا غیرفعال است.",
    },
    RiskReason.STOP_REQUIRED: {
        "en": "A stop loss is required.",
        "fa": "حد ضرر الزامی است.",
    },
    RiskReason.STOP_TOO_TIGHT: {
        "en": "The stop loss is tighter than the {limit}-pip minimum.",
        "fa": "حد ضرر از حداقل {limit} پیپ کمتر است.",
    },
    RiskReason.STOP_TOO_WIDE: {
        "en": "The stop loss is wider than the {limit}-pip maximum.",
        "fa": "حد ضرر از حداکثر {limit} پیپ بیشتر است.",
    },
    RiskReason.SPREAD_TOO_HIGH: {
        "en": "The spread is above the {limit}-pip limit.",
        "fa": "اسپرد از حد {limit} پیپ بیشتر است.",
    },
    RiskReason.SLIPPAGE_TOO_HIGH: {
        "en": "Slippage is above the {limit}-pip limit.",
        "fa": "لغزش قیمت از حد {limit} پیپ بیشتر است.",
    },
    RiskReason.POSITION_LIMIT: {
        "en": "The maximum of {limit} open positions is reached.",
        "fa": "حداکثر {limit} پوزیشن باز پر شده است.",
    },
    RiskReason.SYMBOL_POSITION_LIMIT: {
        "en": "The per-symbol position limit is reached.",
        "fa": "حد پوزیشن هر نماد پر شده است.",
    },
    RiskReason.LOT_LIMIT: {
        "en": "Volume was reduced to the {limit}-lot limit.",
        "fa": "حجم تا حد {limit} لات کاهش یافت.",
    },
    RiskReason.BELOW_MIN_LOT: {
        "en": "The calculated volume is below the minimum lot.",
        "fa": "حجم محاسبه‌شده کمتر از حداقل لات است.",
    },
    RiskReason.RISK_PER_TRADE: {
        "en": "Volume was reduced to the {limit}% per-trade risk cap.",
        "fa": "حجم تا سقف ریسک {limit} درصدی هر معامله کاهش یافت.",
    },
    RiskReason.TOTAL_RISK: {
        "en": "The total open risk would exceed the {limit}% cap.",
        "fa": "ریسک کل باز از سقف {limit} درصد بیشتر می‌شود.",
    },
    RiskReason.DAILY_LOSS: {
        "en": "The {limit}% daily loss limit was reached.",
        "fa": "حد ضرر روزانه {limit} درصد پر شد.",
    },
    RiskReason.WEEKLY_LOSS: {
        "en": "The {limit}% weekly loss limit was reached.",
        "fa": "حد ضرر هفتگی {limit} درصد پر شد.",
    },
    RiskReason.DRAWDOWN: {
        "en": "The {limit}% drawdown limit was reached.",
        "fa": "حد افت سرمایه {limit} درصد پر شد.",
    },
    RiskReason.TRADES_PER_DAY: {
        "en": "The daily trade limit of {limit} was reached.",
        "fa": "حد {limit} معامله در روز پر شد.",
    },
    RiskReason.CONSECUTIVE_LOSSES: {
        "en": "{limit} consecutive losses reached the pause limit.",
        "fa": "{limit} ضرر پیاپی به حد توقف رسید.",
    },
    RiskReason.FREE_MARGIN: {
        "en": "Free margin is below the required level.",
        "fa": "مارجین آزاد کمتر از حد لازم است.",
    },
    RiskReason.MARGIN_LEVEL: {
        "en": "Margin level is below the {limit}% floor.",
        "fa": "سطح مارجین کمتر از کف {limit} درصد است.",
    },
    RiskReason.FRIDAY_FLAT: {
        "en": "New entries are blocked before the weekend.",
        "fa": "ورود جدید پیش از پایان هفته مسدود است.",
    },
    RiskReason.WEEKEND_FLAT: {
        "en": "New entries are blocked over the weekend.",
        "fa": "ورود جدید در آخر هفته مسدود است.",
    },
}


def risk_message(
    reason: RiskReason,
    language: Language,
    **values: object,
) -> str:
    copy = MESSAGES[reason]
    template = copy.get(language, copy["en"])
    return template.format(**values)
