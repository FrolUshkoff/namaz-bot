from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder


def main_menu(subscribed: bool = False) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="🕌 Время намаза сегодня"),
    )
    if subscribed:
        builder.row(KeyboardButton(text="🔕 Отписаться от уведомлений"))
    else:
        builder.row(KeyboardButton(text="🔔 Подписаться на уведомления"))
    builder.row(
        KeyboardButton(text="📍 Изменить город"),
        KeyboardButton(text="ℹ️ О боте"),
    )
    return builder.as_markup(resize_keyboard=True)


def admin_menu() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="📊 Статистика"),
        KeyboardButton(text="📢 Рассылка"),
    )
    builder.row(KeyboardButton(text="🔙 Главное меню"))
    return builder.as_markup(resize_keyboard=True)


def cancel_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True)


def confirm_broadcast() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Отправить", callback_data="broadcast_confirm"),
        InlineKeyboardButton(text="❌ Отмена",   callback_data="broadcast_cancel"),
    )
    return builder.as_markup()
