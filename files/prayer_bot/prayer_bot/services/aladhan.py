import aiohttp
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

PRAYER_NAMES = {
    "Fajr":    "🌙 Фаджр",
    "Dhuhr":   "☀️ Зухр",
    "Asr":     "🌤 Аср",
    "Maghrib": "🌅 Магриб",
    "Isha":    "🌃 Иша",
}


class AladhanService:
    BASE_URL = "https://api.aladhan.com/v1"

    def __init__(self):
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_prayer_times(self, city: str, country: str,
                                date: Optional[str] = None) -> Optional[dict]:
        """Fetch prayer times from Aladhan API."""
        if date is None:
            date = datetime.now().strftime("%d-%m-%Y")

        session = await self._get_session()
        url = f"{self.BASE_URL}/timingsByCity/{date}"
        params = {
            "city": city,
            "country": country,
            "method": 14,   # Union des organisations islamiques de France (UOIF) – близкий к России
        }

        try:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    logger.error("Aladhan API вернул статус %s", resp.status)
                    return None
                data = await resp.json()
                if data.get("code") != 200:
                    logger.error("Aladhan API ошибка: %s", data)
                    return None
                timings = data["data"]["timings"]
                return {
                    "Fajr":    timings["Fajr"],
                    "Dhuhr":   timings["Dhuhr"],
                    "Asr":     timings["Asr"],
                    "Maghrib": timings["Maghrib"],
                    "Isha":    timings["Isha"],
                }
        except Exception as exc:
            logger.exception("Ошибка при запросе к Aladhan API: %s", exc)
            return None

    @staticmethod
    def format_prayer_schedule(timings: dict, city: str, date: str) -> str:
        lines = [
            f"🕌 <b>Расписание намазов</b>",
            f"📍 {city}  |  📅 {date}",
            "",
        ]
        for key, ru_name in PRAYER_NAMES.items():
            time_val = timings.get(key, "—")
            lines.append(f"{ru_name}: <b>{time_val}</b>")
        return "\n".join(lines)
