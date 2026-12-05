"""Tests for the Telegram bot start/app/help behavior."""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock

import pytest
from aiogram.types import Message
from pydantic_settings import SettingsConfigDict
from smart_bot.handlers import help_command, start, start_reply
from smart_core.config import Settings

WEBAPP_URL = "https://example.com/app"


class BotSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings() -> BotSettings:
    return BotSettings.model_validate(
        {
            "jwt_secret": "x" * 32,
            "telegram_bot_token": "123:test-token",
            "telegram_bot_username": "s_m_a_r_t_trader_bot",
            "telegram_webapp_url": WEBAPP_URL,
        }
    )


def test_start_reply_is_localized_and_opens_the_webapp() -> None:
    en_text, en_keyboard = start_reply("en", settings())
    assert "Welcome to Smart" in en_text
    en_button = en_keyboard.inline_keyboard[0][0]
    assert en_button.text == "Open Smart"
    assert en_button.web_app is not None
    assert en_button.web_app.url == WEBAPP_URL

    fa_text, fa_keyboard = start_reply("fa", settings())
    assert "خوش آمدید" in fa_text
    assert fa_keyboard.inline_keyboard[0][0].text == "باز کردن Smart"


@pytest.mark.asyncio
async def test_start_handler_answers_with_a_localized_button() -> None:
    fake = SimpleNamespace(
        from_user=SimpleNamespace(language_code="fa"),
        answer=AsyncMock(),
    )

    await start(cast(Message, fake), settings())

    fake.answer.assert_awaited_once()
    call = fake.answer.await_args
    assert call is not None
    assert "خوش آمدید" in call.args[0]
    keyboard = call.kwargs["reply_markup"]
    assert keyboard.inline_keyboard[0][0].web_app.url == WEBAPP_URL


@pytest.mark.asyncio
async def test_help_is_localized() -> None:
    fake = SimpleNamespace(
        from_user=SimpleNamespace(language_code="en"),
        answer=AsyncMock(),
    )

    await help_command(cast(Message, fake))

    fake.answer.assert_awaited_once()
    call = fake.answer.await_args
    assert call is not None
    assert "/app" in call.args[0]
