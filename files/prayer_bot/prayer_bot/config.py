import os
from dataclasses import dataclass


@dataclass
class Config:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
    ADMIN_IDS: list[int] = None
    DATABASE_URL: str = os.getenv("DATABASE_URL", "prayer_bot.db")
    DEFAULT_CITY: str = "Moscow"
    DEFAULT_COUNTRY: str = "Russia"
    TIMEZONE: str = "Europe/Moscow"
    ALADHAN_API_URL: str = "https://api.aladhan.com/v1"

    def __post_init__(self):
        admin_ids_str = os.getenv("ADMIN_IDS", "")
        if admin_ids_str:
            self.ADMIN_IDS = [int(id_.strip()) for id_ in admin_ids_str.split(",") if id_.strip()]
        else:
            self.ADMIN_IDS = []
