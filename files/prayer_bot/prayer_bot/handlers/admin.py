import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from keyboards import admin_menu, cancel_keyboard, confirm_broadcast, main_menu

logger = logging.getLogger(__name__)
router = Router()


class AdminForm(StatesGroup):
    waiting_broadcast = State()


def is_admin(user_id: int, config: Config) -> bool:
    return user_id in config.ADMIN_IDS


# ── /admin ────────────────────────────────────────────────
@router.message(Command("admin"))
async def cmd_admin(message: Message, config: Config):
    if not is_admin(message.from_user.id, config):
        await message.answer("⛔ У вас нет прав администратора.")
        return
    await message.answer(
        "🔐 <b>Панель администратора</b>\n\nВыберите действие:",
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )


# ── Статистика ────────────────────────────────────────────
@router.message(F.text == "📊 Статистика")
async def admin_stats(message: Message, db: Database, config: Config):
    if not is_admin(message.from_user.id, config):
        return
    total = await db.get_total_users_count()
    subs = await db.get_subscribers_count()
    await message.answer(
        "📊 <b>Статистика бота</b>\n\n"
        f"👥 Всего пользователей: <b>{total}</b>\n"
        f"🔔 Подписчиков: <b>{subs}</b>\n"
        f"🔕 Не подписаны: <b>{total - subs}</b>\n\n"
        f"🕐 Обновлено: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )


# ── Рассылка ──────────────────────────────────────────────
@router.message(F.text == "📢 Рассылка")
async def admin_broadcast_start(message: Message, state: FSMContext, config: Config):
    if not is_admin(message.from_user.id, config):
        return
    await state.set_state(AdminForm.waiting_broadcast)
    await message.answer(
        "✍️ <b>Введите сообщение для рассылки</b>\n\n"
        "Сообщение будет отправлено всем подписчикам.\n"
        "Поддерживается HTML-разметка (<b>жирный</b>, <i>курсив</i>).",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


@router.message(AdminForm.waiting_broadcast, F.text == "❌ Отмена")
async def broadcast_cancel_text(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Рассылка отменена.", reply_markup=admin_menu())


@router.message(AdminForm.waiting_broadcast)
async def admin_broadcast_preview(message: Message, state: FSMContext, db: Database):
    subs_count = await db.get_subscribers_count()
    await state.update_data(broadcast_text=message.text, broadcast_html=message.html_text)
    await message.answer(
        f"📋 <b>Предпросмотр рассылки:</b>\n\n"
        f"{message.html_text}\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"Будет отправлено <b>{subs_count}</b> подписчикам.\n"
        f"Подтвердить отправку?",
        parse_mode="HTML",
        reply_markup=confirm_broadcast(),
    )


@router.callback_query(F.data == "broadcast_confirm")
async def broadcast_confirm(callback: CallbackQuery, state: FSMContext, db: Database, config: Config):
    if not is_admin(callback.from_user.id, config):
        await callback.answer("⛔ Нет прав!", show_alert=True)
        return

    data = await state.get_data()
    text = data.get("broadcast_html", "")
    await state.clear()

    subscribers = await db.get_subscribers()
    await callback.message.edit_text(
        f"📤 Начинаю рассылку для {len(subscribers)} подписчиков..."
    )

    sent = 0
    failed = 0
    for sub in subscribers:
        try:
            await callback.message.bot.send_message(
                sub["user_id"],
                f"📢 <b>Сообщение от администратора:</b>\n\n{text}",
                parse_mode="HTML",
            )
            sent += 1
        except TelegramAPIError as e:
            logger.warning("Не удалось отправить рассылку пользователю %s: %s", sub["user_id"], e)
            failed += 1

    await callback.message.answer(
        f"✅ <b>Рассылка завершена!</b>\n\n"
        f"📨 Отправлено: <b>{sent}</b>\n"
        f"❌ Ошибок: <b>{failed}</b>",
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )


@router.callback_query(F.data == "broadcast_cancel")
async def broadcast_cancel_cb(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Рассылка отменена.")
    await callback.message.answer("Возврат в меню:", reply_markup=admin_menu())


# ── Назад ─────────────────────────────────────────────────
@router.message(F.text == "🔙 Главное меню")
async def back_to_main(message: Message, db: Database, config: Config):
    if not is_admin(message.from_user.id, config):
        return
    row = await db.get_user(message.from_user.id)
    subscribed = bool(row["subscribed"]) if row else False
    await message.answer("Главное меню:", reply_markup=main_menu(subscribed))
