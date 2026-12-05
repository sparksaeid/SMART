# ruff: noqa: RUF001 - Persian user-facing copy is intentional.
"""Localized bot copy (fa/en)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BotMessages:
    start: str
    app: str
    help: str
    open_app: str


_EN = BotMessages(
    start=(
        "Welcome to Smart.\n\n"
        "Open the Mini App to connect an account, explore strategies and run backtests."
    ),
    app="Open the Smart Mini App from the button below.",
    help=(
        "Commands:\n"
        "/start - Welcome and open the app\n"
        "/app - Open the Mini App\n"
        "/help - Show this help"
    ),
    open_app="Open Smart",
)

_FA = BotMessages(
    start=(
        "به Smart خوش آمدید.\n\n"
        "برای وصل کردن حساب، دیدن استراتژی‌ها و اجرای بک‌تست، Mini App را باز کنید."
    ),
    app="Smart Mini App را از دکمه‌ی زیر باز کنید.",
    help=(
        "دستورها:\n/start - خوش‌آمد و باز کردن اپ\n/app - باز کردن Mini App\n/help - نمایش راهنما"
    ),
    open_app="باز کردن Smart",
)

MESSAGES: dict[str, BotMessages] = {"en": _EN, "fa": _FA}


def language_for(code: str | None) -> str:
    return "fa" if code and code.lower().startswith("fa") else "en"


def messages_for(language: str) -> BotMessages:
    return MESSAGES.get(language, _EN)
