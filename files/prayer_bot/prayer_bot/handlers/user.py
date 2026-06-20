import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from config import Config
from database import Database
from keyboards import main_menu, cancel_keyboard
from services.aladhan import AladhanService, PRAYER_NAMES

logger = logging.getLogger(__name__)
router = Router()
aladhan = AladhanService()


class CityForm(StatesGroup):
    waiting_for_city = State()


# ── /start ────────────────────────────────────────────────
@router.message(CommandStart())
async def cmd_start(message: Message, db: Database, config: Config):
    user = message.from_user
    await db.upsert_user(user.id, user.username or "", user.full_name)
    row = await db.get_user(user.id)
    subscribed = bool(row["subscribed"]) if row else False

    await message.answer(
        f"🕌 <b>Ассаляму алейкум, {user.first_name}!</b>\n\n"
        "Я ваш личный помощник для отслеживания времени намаза.\n\n"
        "📌 <b>Что я умею:</b>\n"
        "• Показывать расписание намазов\n"
        "• Отправлять напоминания за 15 минут до намаза\n"
        "• Уведомлять в момент наступления намаза\n"
        "• Поддерживать разные города\n\n"
        f"📍 Ваш город: <b>{row['city'] if row else config.DEFAULT_CITY}</b>\n\n"
        "Выберите действие в меню ниже 👇",
        parse_mode="HTML",
        reply_markup=main_menu(subscribed),
    )


# ── Время намаза ──────────────────────────────────────────
@router.message(F.text == "🕌 Время намаза сегодня")
async def show_prayer_times(message: Message, db: Database):
    row = await db.get_user(message.from_user.id)
    city = row["city"] if row else "Moscow"
    country = row["country"] if row else "Russia"

    today = datetime.now().strftime("%d-%m-%Y")
    today_display = datetime.now().strftime("%d.%m.%Y")

    # Try cache first
    cached = await db.get_prayer_times(city, country, today)
    if cached:
        timings = {
            "Fajr": cached["fajr"], "Dhuhr": cached["dhuhr"],
            "Asr": cached["asr"], "Maghrib": cached["maghrib"], "Isha": cached["isha"],
        }
    else:
        await message.answer("⏳ Загружаю расписание...")
        timings = await aladhan.get_prayer_times(city, country, today)
        if timings:
            await db.save_prayer_times(city, country, today,
                                        timings["Fajr"], timings["Dhuhr"],
                                        timings["Asr"], timings["Maghrib"], timings["Isha"])

    if not timings:
        await message.answer(
            "❌ Не удалось получить расписание намазов.\n"
            "Проверьте правильность названия города или попробуйте позже."
        )
        return

    text = aladhan.format_prayer_schedule(timings, city, today_display)
    subscribed = bool(row["subscribed"]) if row else False
    await message.answer(text, parse_mode="HTML", reply_markup=main_menu(subscribed))


# ── Подписка / отписка ────────────────────────────────────
@router.message(F.text == "🔔 Подписаться на уведомления")
async def subscribe(message: Message, db: Database):
    await db.upsert_user(
        message.from_user.id,
        message.from_user.username or "",
        message.from_user.full_name,
    )
    await db.set_subscription(message.from_user.id, True)
    row = await db.get_user(message.from_user.id)
    await message.answer(
        "✅ <b>Вы подписались на уведомления о намазе!</b>\n\n"
        "Я буду напоминать вам:\n"
        "• За 15 минут до каждого намаза ⏰\n"
        "• В момент наступления намаза 🕌\n\n"
        f"📍 Город: <b>{row['city']}</b>",
        parse_mode="HTML",
        reply_markup=main_menu(True),
    )


@router.message(F.text == "🔕 Отписаться от уведомлений")
async def unsubscribe(message: Message, db: Database):
    await db.set_subscription(message.from_user.id, False)
    await message.answer(
        "🔕 <b>Вы отписались от уведомлений.</b>\n\n"
        "Вы всегда можете снова подписаться, нажав кнопку «🔔 Подписаться».",
        parse_mode="HTML",
        reply_markup=main_menu(False),
    )


# ── Изменить город ────────────────────────────────────────
@router.message(F.text == "📍 Изменить город")
async def ask_city(message: Message, state: FSMContext):
    await state.set_state(CityForm.waiting_for_city)
    await message.answer(
        "📍 <b>Введите название вашего города</b>\n\n"
        "Примеры:\n"
        "• <code>Москва</code>\n"
        "• <code>Казань</code>\n"
        "• <code>Санкт-Петербург</code>\n"
        "• <code>Dubai</code>\n"
        "• <code>Istanbul</code>",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


@router.message(CityForm.waiting_for_city, F.text == "❌ Отмена")
async def cancel_city(message: Message, state: FSMContext, db: Database):
    await state.clear()
    row = await db.get_user(message.from_user.id)
    subscribed = bool(row["subscribed"]) if row else False
    await message.answer("❌ Изменение города отменено.", reply_markup=main_menu(subscribed))


@router.message(CityForm.waiting_for_city)
async def process_city(message: Message, state: FSMContext, db: Database):
    city_input = message.text.strip()

    # Quick API check
    timings = await aladhan.get_prayer_times(city_input, "")
    if not timings:
        await message.answer(
            f"❌ Город <b>{city_input}</b> не найден.\n\n"
            "Попробуйте ввести название на английском языке, например:\n"
            "<code>Kazan</code>, <code>Moscow</code>, <code>Dubai</code>",
            parse_mode="HTML",
        )
        return

    await db.set_city(message.from_user.id, city_input, "")
    await state.clear()
    row = await db.get_user(message.from_user.id)
    subscribed = bool(row["subscribed"]) if row else False

    await message.answer(
        f"✅ <b>Город изменён на {city_input}!</b>",
        parse_mode="HTML",
        reply_markup=main_menu(subscribed),
    )


# ── О боте ────────────────────────────────────────────────
@router.message(F.text == "ℹ️ О боте")
async def about(message: Message, db: Database):
    row = await db.get_user(message.from_user.id)
    subscribed = bool(row["subscribed"]) if row else False
    await message.answer(
        "🕌 <b>Бот времени намаза</b>\n\n"
        "Этот бот помогает мусульманам не пропустить ни одного намаза.\n\n"
        "📡 <b>Источник данных:</b> Aladhan API\n"
        "🔔 <b>Уведомления:</b> за 15 минут и в момент намаза\n"
        "🕐 <b>Намазы:</b> Фаджр, Зухр, Аср, Магриб, Иша\n\n"
        "Если у вас есть вопросы или пожелания — обращайтесь к администратору.",
        parse_mode="HTML",
        reply_markup=main_menu(subscribed),
    )


# ── /help ─────────────────────────────────────────────────
@router.message(Command("help"))
async def cmd_help(message: Message, db: Database):
    row = await db.get_user(message.from_user.id)
    subscribed = bool(row["subscribed"]) if row else False
    await message.answer(
        "📋 <b>Доступные команды:</b>\n\n"
        "/start — главное меню\n"
        "/help — эта справка\n"
        "/times — расписание на сегодня\n"
        "/subscribe — подписаться на уведомления\n"
        "/unsubscribe — отписаться от уведомлений",
        parse_mode="HTML",
        reply_markup=main_menu(subscribed),
    )


@router.message(Command("times"))
async def cmd_times(message: Message, db: Database):
    await show_prayer_times(message, db)


@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message, db: Database):
    await subscribe(message, db)


@router.message(Command("unsubscribe"))
async def cmd_unsubscribe(message: Message, db: Database):
    await unsubscribe(message, db)
