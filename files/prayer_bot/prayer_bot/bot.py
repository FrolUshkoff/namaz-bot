import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import Config
from database import Database
from handlers.user import router as user_router
from handlers.admin import router as admin_router
from services.scheduler import PrayerScheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    config = Config()
    db = Database(config.DATABASE_URL)
    await db.init()

    bot = Bot(token=config.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    dp["config"] = config
    dp["db"] = db

    dp.include_router(user_router)
    dp.include_router(admin_router)

    scheduler = PrayerScheduler(bot, db, config)
    await scheduler.start()

    logger.info("Бот запущен!")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await scheduler.stop()
        await bot.session.close()
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
