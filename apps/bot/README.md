# apps/bot

aiogram 3 Telegram bot for Smart.

## Commands

- `/start` - localized welcome with the Mini App button
- `/app` - open the Mini App
- `/help` - command help

## Run

```powershell
uv run smart-bot
```

Requires `TELEGRAM_BOT_TOKEN` and `TELEGRAM_WEBAPP_URL` in `.env` (ignored). The default menu button
and bot commands are configured at startup. Tests use a fake token and never call Telegram.
