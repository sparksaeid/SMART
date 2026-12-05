"""Bot keyboards, including the Mini App entry button."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from .i18n import messages_for


def open_app_keyboard(language: str, url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=messages_for(language).open_app,
                    web_app=WebAppInfo(url=url),
                )
            ]
        ]
    )
