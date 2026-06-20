import aiosqlite
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[aiosqlite.Connection] = None

    async def init(self):
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._create_tables()
        logger.info("База данных инициализирована")

    async def close(self):
        if self._conn:
            await self._conn.close()

    async def _create_tables(self):
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                full_name   TEXT,
                city        TEXT    DEFAULT 'Moscow',
                country     TEXT    DEFAULT 'Russia',
                subscribed  INTEGER DEFAULT 0,
                created_at  TEXT    DEFAULT (datetime('now')),
                updated_at  TEXT    DEFAULT (datetime('now'))
            )
        """)
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS prayer_times (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                city        TEXT,
                country     TEXT,
                date        TEXT,
                fajr        TEXT,
                dhuhr       TEXT,
                asr         TEXT,
                maghrib     TEXT,
                isha        TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            )
        """)
        await self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_prayer_times_city_date
            ON prayer_times(city, country, date)
        """)
        await self._conn.commit()

    # ── Users ──────────────────────────────────────────────
    async def upsert_user(self, user_id: int, username: str, full_name: str):
        await self._conn.execute("""
            INSERT INTO users (user_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username   = excluded.username,
                full_name  = excluded.full_name,
                updated_at = datetime('now')
        """, (user_id, username, full_name))
        await self._conn.commit()

    async def get_user(self, user_id: int) -> Optional[aiosqlite.Row]:
        async with self._conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            return await cur.fetchone()

    async def set_subscription(self, user_id: int, subscribed: bool):
        await self._conn.execute(
            "UPDATE users SET subscribed = ?, updated_at = datetime('now') WHERE user_id = ?",
            (1 if subscribed else 0, user_id)
        )
        await self._conn.commit()

    async def set_city(self, user_id: int, city: str, country: str):
        await self._conn.execute(
            "UPDATE users SET city = ?, country = ?, updated_at = datetime('now') WHERE user_id = ?",
            (city, country, user_id)
        )
        await self._conn.commit()

    async def get_subscribers(self) -> list:
        async with self._conn.execute(
            "SELECT * FROM users WHERE subscribed = 1"
        ) as cur:
            return await cur.fetchall()

    async def get_subscribers_count(self) -> int:
        async with self._conn.execute(
            "SELECT COUNT(*) FROM users WHERE subscribed = 1"
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0

    async def get_total_users_count(self) -> int:
        async with self._conn.execute("SELECT COUNT(*) FROM users") as cur:
            row = await cur.fetchone()
            return row[0] if row else 0

    # ── Prayer times ───────────────────────────────────────
    async def save_prayer_times(self, city: str, country: str, date: str,
                                 fajr: str, dhuhr: str, asr: str,
                                 maghrib: str, isha: str):
        await self._conn.execute("""
            INSERT OR REPLACE INTO prayer_times (city, country, date, fajr, dhuhr, asr, maghrib, isha)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (city, country, date, fajr, dhuhr, asr, maghrib, isha))
        await self._conn.commit()

    async def get_prayer_times(self, city: str, country: str, date: str) -> Optional[aiosqlite.Row]:
        async with self._conn.execute(
            "SELECT * FROM prayer_times WHERE city = ? AND country = ? AND date = ?",
            (city, country, date)
        ) as cur:
            return await cur.fetchone()
