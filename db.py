import aiosqlite
from datetime import datetime, timezone

DB_PATH = "lumi_vpn.sqlite3"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            registered_at TEXT NOT NULL,
            subscription_active INTEGER NOT NULL DEFAULT 0,
            trial_used INTEGER NOT NULL DEFAULT 0,
            is_blocked INTEGER NOT NULL DEFAULT 0
        )
        """)
        await db.commit()

async def register_user(user_id: int, username: str | None, first_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR IGNORE INTO users
            (user_id, username, first_name, registered_at)
            VALUES (?, ?, ?, ?)""",
            (user_id, username, first_name, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")),
        )
        await db.execute("UPDATE users SET username=?, first_name=? WHERE user_id=?",
                         (username, first_name, user_id))
        await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

async def count_users():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        return (await cur.fetchone())[0]

async def list_users(limit=20):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT user_id, username, registered_at FROM users ORDER BY rowid DESC LIMIT ?", (limit,))
        return [dict(row) for row in await cur.fetchall()]

async def set_demo_subscription(user_id: int, trial: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        if trial:
            await db.execute("UPDATE users SET subscription_active=1, trial_used=1 WHERE user_id=?", (user_id,))
        else:
            await db.execute("UPDATE users SET subscription_active=1 WHERE user_id=?", (user_id,))
        await db.commit()

async def set_blocked(user_id: int, blocked: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_blocked=? WHERE user_id=?", (int(blocked), user_id))
        await db.commit()

async def is_blocked(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT is_blocked FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return bool(row[0]) if row else False

async def get_user_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users")
        return [row[0] for row in await cur.fetchall()]
