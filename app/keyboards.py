from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def options_kb(values: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for value in values:
        text = value if value.isupper() else value.capitalize()
        builder.button(text=text, callback_data=f"val:{value}")
    builder.adjust(2)
    return builder.as_markup()


def contact_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Поделиться контактом", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="или введите номер вручную",
    )


def photos_done_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Готово", callback_data="photos:done")
    return builder.as_markup()


def confirm_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="confirm:send")
    builder.button(text="✏️ Исправить", callback_data="confirm:edit")
    builder.adjust(2)
    return builder.as_markup()


EDIT_FIELDS = {
    "description": "📝 Описание",
    "category": "🔧 Категорию",
    "urgency": "⚡ Срочность",
    "location": "📍 Место",
    "cargo": "📦 Груз",
    "photos": "📷 Фото",
}


def edit_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for key, title in EDIT_FIELDS.items():
        builder.button(text=title, callback_data=f"edit:{key}")
    builder.button(text="⬅️ Назад", callback_data="edit:back")
    builder.adjust(2)
    return builder.as_markup()


def dispatcher_kb(request_id: int, status: str) -> InlineKeyboardMarkup | None:
    builder = InlineKeyboardBuilder()
    if status == "new":
        builder.button(text="👌 Принял", callback_data=f"status:{request_id}:accepted")
    if status in ("new", "accepted"):
        builder.button(text="🚑 Помощь выехала", callback_data=f"status:{request_id}:dispatched")
    markup = builder.as_markup()
    return markup if markup.inline_keyboard else None
