import asyncio
import logging
from datetime import datetime, timedelta
import pytz

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from database import Database
from config import Config
from services.aladhan import AladhanService, PRAYER_NAMES

logger = logging.getLogger(__name__)

PRAYERS_ORDER = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]


def _parse_time(time_str: str, tz: pytz.BaseTzInfo) -> datetime:
    """Parse HH:MM string to today's aware datetime."""
    now = datetime.now(tz)
    h, m = map(int, time_str.split(":"))
    return now.replace(hour=h, minute=m, second=0, microsecond=0)


class PrayerScheduler:
    def __init__(self, bot: Bot, db: Database, config: Config):
        self.bot = bot
        self.db = db
        self.config = config
        self.aladhan = AladhanService()
        self.tz = pytz.timezone(config.TIMEZONE)
        self._tasks: list[asyncio.Task] = []
        self._running = False

    async def start(self):
        self._running = True
        task = asyncio.create_task(self._daily_loop())
        self._tasks.append(task)
        logger.info("Планировщик намазов запущен")

    async def stop(self):
        self._running = False
        for t in self._tasks:
            t.cancel()
        await self.aladhan.close()

    # ── Main loop ──────────────────────────────────────────
    async def _daily_loop(self):
        while self._running:
            try:
                await self._schedule_day()
            except Exception as exc:
                logger.exception("Ошибка в daily_loop: %s", exc)

            # Sleep until next midnight + 1 minute
            now = datetime.now(self.tz)
            tomorrow = (now + timedelta(days=1)).replace(
                hour=0, minute=1, second=0, microsecond=0
            )
            sleep_seconds = (tomorrow - now).total_seconds()
            logger.info("Следующее обновление расписания через %.0f сек.", sleep_seconds)
            await asyncio.sleep(sleep_seconds)

    async def _schedule_day(self):
        """Fetch today's prayer times and schedule all notifications."""
        today = datetime.now(self.tz).strftime("%d-%m-%Y")
        today_display = datetime.now(self.tz).strftime("%d.%m.%Y")

        # Gather unique cities from subscribers
        subscribers = await self.db.get_subscribers()
        cities: dict[tuple, dict] = {}  # (city, country) -> timings

        for sub in subscribers:
            key = (sub["city"], sub["country"])
            if key not in cities:
                timings = await self.aladhan.get_prayer_times(sub["city"], sub["country"], today)
                if timings:
                    await self.db.save_prayer_times(
                        sub["city"], sub["country"], today,
                        timings["Fajr"], timings["Dhuhr"],
                        timings["Asr"], timings["Maghrib"], timings["Isha"]
                    )
                cities[key] = timings

        # Schedule individual prayer notifications
        for prayer in PRAYERS_ORDER:
            task = asyncio.create_task(
                self._wait_and_notify(prayer, cities, subscribers, today_display)
            )
            self._tasks.append(task)

    async def _wait_and_notify(self, prayer: str, cities: dict,
                                subscribers, date_display: str):
        """Wait until 15 min before prayer, send reminder, then wait and send at prayer time."""
        now = datetime.now(self.tz)

        # Find earliest occurrence of this prayer across cities
        # We'll notify each subscriber based on their own city
        for sub in subscribers:
            key = (sub["city"], sub["country"])
            timings = cities.get(key)
            if not timings:
                continue

            time_str = timings.get(prayer)
            if not time_str:
                continue

            prayer_dt = _parse_time(time_str, self.tz)

            # Skip if already passed (more than 1 min ago)
            if prayer_dt < now - timedelta(minutes=1):
                continue

            reminder_dt = prayer_dt - timedelta(minutes=15)

            asyncio.create_task(
                self._notify_subscriber(sub["user_id"], prayer, time_str,
                                        prayer_dt, reminder_dt, date_display)
            )

    async def _notify_subscriber(self, user_id: int, prayer: str,
                                   time_str: str, prayer_dt: datetime,
                                   reminder_dt: datetime, date_display: str):
        now = datetime.now(self.tz)
        ru_name = PRAYER_NAMES[prayer]

        # Reminder (15 min before)
        if reminder_dt > now:
            wait = (reminder_dt - now).total_seconds()
            await asyncio.sleep(wait)
            try:
                await self.bot.send_message(
                    user_id,
                    f"⏰ <b>Напоминание!</b>\n\n"
                    f"Через 15 минут наступит время намаза\n"
                    f"{ru_name}: <b>{time_str}</b>\n\n"
                    f"📅 {date_display}",
                    parse_mode="HTML"
                )
            except TelegramAPIError as e:
                logger.warning("Не удалось отправить напоминание %s пользователю %s: %s",
                               prayer, user_id, e)

        # Actual prayer time
        now = datetime.now(self.tz)
        if prayer_dt > now:
            wait = (prayer_dt - now).total_seconds()
            await asyncio.sleep(wait)
        try:
            await self.bot.send_message(
                user_id,
                f"🕌 <b>Время намаза!</b>\n\n"
                f"{ru_name}: <b>{time_str}</b>\n\n"
                f"Да примет Аллах ваш намаз! 🤲\n"
                f"📅 {date_display}",
                parse_mode="HTML"
            )
        except TelegramAPIError as e:
            logger.warning("Не удалось отправить уведомление о намазе %s пользователю %s: %s",
                           prayer, user_id, e)
