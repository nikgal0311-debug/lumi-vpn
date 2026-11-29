# Lumi VPN — Starter v2

Telegram bot on Python, aiogram 3 and SQLite.

## Features
- User registration on `/start`.
- Profile: real Telegram ID, username, first name, first-launch timestamp.
- Seven main menu buttons.
- Demo server selection and demo subscription.
- Telegram admin panel: `/admin`.
- Admin stats, latest users, broadcast, block and unblock.
- Admin commands: `/block ID`, `/unblock ID`, `/broadcast Message`.

## Run on a computer
1. Install Python 3.11+.
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Copy `.env.example` to `.env`.
4. Set `BOT_TOKEN` to a NEW token from BotFather.
5. Set `ADMIN_IDS` to your numeric Telegram ID.
6. Run `python bot.py`.

## Important
- `registered_at` is the first time a user starts THIS bot, not the date their Telegram account was created.
- VPN connection and payment are demo-only. No real VPN access or charges are provided.
- Never share your bot token. If it appeared in a screenshot or chat, revoke it using @BotFather `/revoke`.
- Keep `.env` private; do not commit it to a public repository.
