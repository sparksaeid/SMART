# ruff: noqa: RUF001 - Persian user-facing copy is intentional.
"""Localized backtest completion/failure bot copy."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BacktestNotification:
    text: str
    button_text: str
    url: str


_COPY = {
    "en": {
        "done": (
            "Backtest finished\n\n{name} is ready. Open the result to review metrics and trades."
        ),
        "failed": (
            "Backtest failed\n\n{name} could not finish. Open Smart to check the error and retry."
        ),
        "button": "Open result",
    },
    "fa": {
        "done": (
            "بک‌تست تمام شد\n\n{name} آماده است. برای دیدن متریک‌ها و معاملات، نتیجه را باز کنید."
        ),
        "failed": (
            "بک‌تست ناموفق بود\n\n{name} کامل نشد. برای بررسی خطا و تلاش دوباره Smart را باز کنید."
        ),
        "button": "باز کردن نتیجه",
    },
}


def render_backtest_notification(
    language: str,
    status: str,
    name: str,
    deep_link: str,
) -> BacktestNotification:
    copy = _COPY["fa" if language.lower().startswith("fa") else "en"]
    kind = "done" if status == "done" else "failed"
    return BacktestNotification(
        text=copy[kind].format(name=name),
        button_text=copy["button"],
        url=deep_link,
    )


@dataclass(frozen=True, slots=True)
class PaperNotification:
    text: str
    button_text: str
    url: str


_PAPER_COPY = {
    "en": {
        "position_opened": "Paper position opened\n\n{name}: {side} {volume} {symbol} at {price}.",
        "position_closed": (
            "Paper position closed\n\n{name}: {symbol} closed at {price}. Profit {profit}."
        ),
        "instance_paused": "Paper run paused\n\n{name} stopped opening new positions.",
        "instance_stopped": (
            "Paper run stopped\n\n{name} is stopped and the simulated book is flat."
        ),
        "version_force_stopped": (
            "Paused by an administrator\n\n{name} uses a strategy version that was "
            "force-stopped. Upgrade the instance to resume."
        ),
        "platform_emergency_stop": (
            "Trading paused by an administrator\n\nAll live instances were paused. "
            "Review the platform status before resuming."
        ),
        "button": "Open instance",
    },
    "fa": {
        "position_opened": "پوزیشن آزمایشی باز شد\n\n{name}: {side} {volume} {symbol} در {price}.",
        "position_closed": (
            "پوزیشن آزمایشی بسته شد\n\n{name}: {symbol} در {price} بسته شد. سود {profit}."
        ),
        "instance_paused": "اجرای آزمایشی موقتاً متوقف شد\n\n{name} ورود جدید را متوقف کرد.",
        "instance_stopped": "اجرای آزمایشی پایان یافت\n\n{name} متوقف شد و حساب مجازی بسته است.",
        "version_force_stopped": (
            "توسط مدیر موقتاً متوقف شد\n\n{name} از نسخه‌ای استفاده می‌کند که متوقف شده است. "
            "برای ادامه، اجرا را ارتقا دهید."
        ),
        "platform_emergency_stop": (
            "معاملات توسط مدیر متوقف شد\n\nهمه اجراهای زنده متوقف شدند. "
            "پیش از ادامه، وضعیت پلتفرم را بررسی کنید."
        ),
        "button": "باز کردن اجرا",
    },
}


def render_paper_notification(
    language: str,
    kind: str,
    name: str,
    deep_link: str,
    *,
    symbol: str = "",
    side: str = "",
    volume: str = "",
    price: str = "",
    profit: str = "",
) -> PaperNotification:
    copy = _PAPER_COPY["fa" if language.lower().startswith("fa") else "en"]
    template = copy.get(kind, copy["instance_paused"])
    return PaperNotification(
        text=template.format(
            name=name,
            symbol=symbol,
            side=side,
            volume=volume,
            price=price,
            profit=profit,
        ),
        button_text=copy["button"],
        url=deep_link,
    )
