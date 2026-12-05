"""Bot command handlers."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardMarkup, Message
from smart_core.config import Settings

from .i18n import language_for, messages_for
from .keyboards import open_app_keyboard

router = Router(name="smart")


def _language(message: Message) -> str:
    user = message.from_user
    return language_for(user.language_code if user else None)


def _webapp_url(settings: Settings) -> str:
    return settings.telegram_webapp_url or settings.public_base_url


def start_reply(language: str, settings: Settings) -> tuple[str, InlineKeyboardMarkup]:
    return messages_for(language).start, open_app_keyboard(language, _webapp_url(settings))


@router.message(CommandStart())
async def start(message: Message, settings: Settings) -> None:
    text, keyboard = start_reply(_language(message), settings)
    await message.answer(text, reply_markup=keyboard)


@router.message(Command("app"))
async def app(message: Message, settings: Settings) -> None:
    language = _language(message)
    await message.answer(
        messages_for(language).app,
        reply_markup=open_app_keyboard(language, _webapp_url(settings)),
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(messages_for(_language(message)).help)
