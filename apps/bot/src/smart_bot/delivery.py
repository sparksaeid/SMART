"""Deliver queued admin broadcasts through the Telegram bot."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from smart_core.config import Settings
from smart_core.logging import get_logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

logger = get_logger(__name__)

BUTTON_TEXT = {"en": "Open app", "fa": "باز کردن برنامه"}
DUE_QUERY = text(
    """
    SELECT n.id::text AS id, n.payload, u.telegram_id, u.language
    FROM notifications n
    JOIN users u ON u.id = n.user_id
    WHERE n.type = 'admin_broadcast'
      AND n.delivered_at IS NULL
      AND (n.deliver_after IS NULL OR n.deliver_after <= :now)
      AND u.deleted_at IS NULL
      AND u.status = 'active'
    ORDER BY n.created_at
    LIMIT :limit
    """
)
MARK_QUERY = text("UPDATE notifications SET delivered_at = :now WHERE id = CAST(:id AS uuid)")


class Sender(Protocol):
    async def send(
        self,
        chat_id: int,
        text: str,
        button_text: str,
        url: str,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class DeliveryStats:
    sent: int
    failed: int


class BotSender:
    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def send(
        self,
        chat_id: int,
        text: str,
        button_text: str,
        url: str,
    ) -> None:
        if not url:
            raise RuntimeError("web app URL is not configured")
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=button_text, web_app=WebAppInfo(url=url))]]
        )
        await self._bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=keyboard,
        )


async def deliver_due(
    database_url: str,
    sender: Sender,
    *,
    url: str,
    now: datetime | None = None,
    limit: int = 50,
) -> DeliveryStats:
    moment = now or datetime.now(UTC)
    sent = failed = 0
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            rows = (
                (
                    await connection.execute(
                        DUE_QUERY,
                        {"now": moment, "limit": limit},
                    )
                )
                .mappings()
                .all()
            )
            for row in rows:
                language = "fa" if str(row["language"]).startswith("fa") else "en"
                text = render_broadcast(dict(row["payload"]), language)
                try:
                    await sender.send(
                        int(row["telegram_id"]),
                        text,
                        BUTTON_TEXT[language],
                        url,
                    )
                except Exception:
                    failed += 1
                    logger.warning(
                        "broadcast_delivery_failed",
                        notification_id=row["id"],
                    )
                    continue
                await connection.execute(
                    MARK_QUERY,
                    {"now": moment, "id": row["id"]},
                )
                sent += 1
    finally:
        await engine.dispose()
    return DeliveryStats(sent=sent, failed=failed)


def render_broadcast(payload: dict[str, object], language: str) -> str:
    title = payload.get(f"title_{language}") or payload.get("title_en") or ""
    body = payload.get(f"body_{language}") or payload.get("body_en") or ""
    return f"{title}\n\n{body}".strip()


async def delivery_loop(bot: Bot, settings: Settings) -> None:
    sender = BotSender(bot)
    url = settings.telegram_webapp_url or settings.public_base_url or ""
    while True:
        try:
            await deliver_due(settings.database_url, sender, url=url)
        except Exception:
            logger.warning("broadcast_delivery_loop_failed", exc_info=True)
        await asyncio.sleep(10)
