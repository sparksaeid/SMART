"""Run the Smart Telegram bot."""

from __future__ import annotations

import asyncio
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from smart_core.config import get_settings
from smart_core.logging import configure_logging

from .delivery import delivery_loop
from .handlers import router
from .i18n import messages_for


async def run() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, json_logs=settings.app_env != "dev")

    token = settings.telegram_bot_token.get_secret_value()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured")

    webapp_url = settings.telegram_webapp_url or settings.public_base_url
    bot = Bot(token=token)
    dispatcher = Dispatcher()
    dispatcher["settings"] = settings
    dispatcher.include_router(router)

    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text=messages_for("en").open_app,
            web_app=WebAppInfo(url=webapp_url),
        )
    )
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Open Smart"),
            BotCommand(command="app", description="Open the Mini App"),
            BotCommand(command="help", description="Help"),
        ]
    )
    delivery = asyncio.create_task(delivery_loop(bot, settings))
    try:
        await dispatcher.start_polling(bot)
    finally:
        delivery.cancel()
        with suppress(asyncio.CancelledError):
            await delivery


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
