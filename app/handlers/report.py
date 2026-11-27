from __future__ import annotations

import io
import logging
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InputMediaPhoto, Message

from app.ai import CARGO_STATES, CATEGORIES, URGENCIES, BreakdownParser
from app.cards import build_card
from app.config import Config
from app.db import Database
from app.keyboards import (
    EDIT_FIELDS,
    confirm_kb,
    dispatcher_kb,
    edit_kb,
    options_kb,
    photos_done_kb,
)
from app.states import Registration, Report

logger = logging.getLogger(__name__)

router = Router(name="report")
router.message.filter(F.chat.type == "private")

MAX_PHOTOS = 5

FIELD_ORDER = ("category", "urgency", "location", "cargo")

FIELD_STATES = {
    "category": Report.category,
    "urgency": Report.urgency,
    "location": Report.location,
    "cargo": Report.cargo,
}

STATE_FIELDS = {state.state: field for field, state in FIELD_STATES.items()}

FIELD_VALUES = {"category": CATEGORIES, "urgency": URGENCIES, "cargo": CARGO_STATES}

FIELD_PROMPTS = {
    "category": "🔧 Что сломалось?",
    "urgency": "⚡ Насколько срочно?",
    "location": "📍 Где вы находитесь? Напишите текстом: трасса, километр, ближайший город.",
    "cargo": "📦 Машина гружёная или пустая?",
}

FIELD_TITLES = {
    "category": "Категория",
    "urgency": "Срочность",
    "location": "Место",
    "cargo": "Груз",
}


# --- старт заявки -----------------------------------------------------------


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def new_report_from_text(
    message: Message, state: FSMContext, db: Database, parser: BreakdownParser
) -> None:
    await _start_report(message, state, db, parser, description=message.text, photos=[])


@router.message(StateFilter(None), F.photo)
async def new_report_from_photo(
    message: Message,
    state: FSMContext,
    db: Database,
    parser: BreakdownParser,
    album: list[Message] | None = None,
) -> None:
    messages = album or [message]
    caption = next((m.caption for m in messages if m.caption), None)
    if caption is None:
        await message.answer("Добавьте к фото описание поломки текстом — что случилось и где.")
        return
    photos = [m.photo[-1].file_id for m in messages if m.photo][:MAX_PHOTOS]
    await _start_report(message, state, db, parser, description=caption, photos=photos)


@router.message(StateFilter(None), F.document)
async def new_report_from_document(
    message: Message,
    state: FSMContext,
    db: Database,
    parser: BreakdownParser,
    album: list[Message] | None = None,
) -> None:
    """Файлы-документы не обрабатываем, но описание из подписи используем."""
    messages = album or [message]
    caption = next((m.caption for m in messages if m.caption), None)
    if caption is None:
        await message.answer(
            "Файлы-документы я не обрабатываю. Опишите поломку текстом, "
            "а снимки отправьте как «Фото» (сжатыми), не как «Файл»."
        )
        return
    await message.answer("📎 Прикреплённые файлы не принимаю — фото попрошу отдельно, сжатыми.")
    await _start_report(message, state, db, parser, description=caption, photos=[])


@router.message(StateFilter(None))
async def unsupported_content(message: Message) -> None:
    await message.answer(
        "Опишите поломку текстом одним сообщением — например: "
        "«Пробил колесо на М3, 240 км, фура гружёная». Фото можно приложить сразу."
    )


async def _start_report(
    message: Message,
    state: FSMContext,
    db: Database,
    parser: BreakdownParser,
    *,
    description: str,
    photos: list[str],
) -> None:
    driver = await db.get_driver(message.from_user.id)
    if driver is None:
        await message.answer("Сначала короткая регистрация. Как вас зовут?")
        await state.set_state(Registration.name)
        return
    # дедупликация: то же сообщение, доставленное повторно, не создаёт вторую заявку
    if await db.request_exists(message.from_user.id, message.message_id):
        await message.answer("Эта заявка уже создана, второй раз не отправляю.")
        return
    note = await message.answer("🤖 Разбираю сообщение...")
    parsed = await parser.parse(description)
    await note.delete()
    await state.update_data(
        description=description,
        source_message_id=message.message_id,
        photos=photos,
        **parsed,
    )
    await _advance(message, state)


# --- уточнения --------------------------------------------------------------


async def _advance(message: Message, state: FSMContext) -> None:
    """Спрашивает первое недостающее поле; когда всё есть — фото, затем сводка."""
    data = await state.get_data()
    for field in FIELD_ORDER:
        if data.get(field) is None:
            await state.set_state(FIELD_STATES[field])
            keyboard = options_kb(FIELD_VALUES[field]) if field in FIELD_VALUES else None
            await message.answer(FIELD_PROMPTS[field], reply_markup=keyboard)
            return
    if not data.get("photos"):
        await state.set_state(Report.photos)
        await message.answer(f"📷 Пришлите фото поломки (от 1 до {MAX_PHOTOS}, можно альбомом).")
        return
    await _show_summary(message, state)


@router.callback_query(
    StateFilter(Report.category, Report.urgency, Report.cargo), F.data.startswith("val:")
)
async def clarify_choice(callback: CallbackQuery, state: FSMContext) -> None:
    field = STATE_FIELDS[await state.get_state()]
    value = callback.data.split(":", 1)[1]
    if value not in FIELD_VALUES[field]:
        await callback.answer("Неизвестный вариант")
        return
    await state.update_data({field: value})
    await callback.message.edit_text(f"{FIELD_TITLES[field]}: {value}")
    await callback.answer()
    await _advance(callback.message, state)


@router.message(Report.location, F.text)
async def clarify_location(message: Message, state: FSMContext) -> None:
    await state.update_data(location=message.text.strip())
    await _advance(message, state)


@router.message(Report.description, F.text)
async def new_description(message: Message, state: FSMContext, parser: BreakdownParser) -> None:
    note = await message.answer("🤖 Разбираю сообщение...")
    parsed = await parser.parse(message.text)
    await note.delete()
    await state.update_data(description=message.text, **parsed)
    await _advance(message, state)


# --- фото -------------------------------------------------------------------


@router.message(Report.photos, F.photo)
async def collect_photos(
    message: Message, state: FSMContext, album: list[Message] | None = None
) -> None:
    data = await state.get_data()
    photos = list(data.get("photos") or [])
    for item in album or [message]:
        if item.photo and len(photos) < MAX_PHOTOS:
            photos.append(item.photo[-1].file_id)
    await state.update_data(photos=photos)
    if len(photos) >= MAX_PHOTOS:
        await message.answer(f"Принял {MAX_PHOTOS} фото — это максимум.")
        await _show_summary(message, state)
    else:
        await message.answer(
            f"📷 Фото: {len(photos)}/{MAX_PHOTOS}. Пришлите ещё или нажмите «Готово».",
            reply_markup=photos_done_kb(),
        )


@router.callback_query(Report.photos, F.data == "photos:done")
async def photos_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("photos"):
        await callback.answer("Нужно хотя бы одно фото", show_alert=True)
        return
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await _show_summary(callback.message, state)


@router.message(Report.photos)
async def photos_only(message: Message) -> None:
    await message.answer("Жду фото 🙂 Пришлите снимок поломки (сжатым фото, не файлом).")


# --- сводка и подтверждение -------------------------------------------------


async def _show_summary(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = (
        "<b>Проверьте заявку:</b>\n\n"
        f"📝 Описание: {escape(data['description'])}\n"
        f"🔧 Категория: {data['category']}\n"
        f"⚡ Срочность: {data['urgency']}\n"
        f"📍 Место: {escape(data['location'])}\n"
        f"📦 Груз: {data['cargo']}\n"
        f"📷 Фото: {len(data['photos'])} шт."
    )
    await state.set_state(Report.confirm)
    await message.answer(text, reply_markup=confirm_kb())


@router.callback_query(Report.confirm, F.data == "confirm:edit")
async def confirm_edit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(Report.edit_choice)
    await callback.message.edit_reply_markup(reply_markup=edit_kb())
    await callback.answer()


@router.callback_query(Report.edit_choice, F.data.startswith("edit:"))
async def edit_field(callback: CallbackQuery, state: FSMContext) -> None:
    choice = callback.data.split(":", 1)[1]
    if choice != "back" and choice not in EDIT_FIELDS:
        await callback.answer("Неизвестный вариант")
        return
    await callback.answer()
    if choice == "back":
        await state.set_state(Report.confirm)
        await callback.message.edit_reply_markup(reply_markup=confirm_kb())
        return
    await callback.message.edit_reply_markup(reply_markup=None)
    if choice == "description":
        await state.set_state(Report.description)
        await callback.message.answer("📝 Опишите поломку заново одним сообщением:")
        return
    if choice == "photos":
        await state.update_data(photos=[])
        await state.set_state(Report.photos)
        await callback.message.answer(f"📷 Пришлите новые фото (от 1 до {MAX_PHOTOS}).")
        return
    # сброс одного поля: _advance сам переспросит именно его
    await state.update_data({choice: None})
    await _advance(callback.message, state)


# --- отправка ---------------------------------------------------------------


@router.callback_query(Report.confirm, F.data == "confirm:send")
async def submit(
    callback: CallbackQuery, state: FSMContext, db: Database, bot: Bot, config: Config
) -> None:
    await callback.answer()
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass  # двойное нажатие
    data = await state.get_data()
    driver = await db.get_driver(callback.from_user.id)
    progress = await callback.message.answer("⏳ Отправляю заявку...")

    photo_urls: list[str] = []
    for index, file_id in enumerate(data["photos"]):
        try:
            buffer = io.BytesIO()
            await bot.download(file_id, destination=buffer)
            photo_urls.append(
                await db.upload_photo(
                    f"{callback.from_user.id}/{data['source_message_id']}_{index}.jpg",
                    buffer.getvalue(),
                )
            )
        except Exception:
            logger.exception("Не удалось сохранить фото в Supabase")

    request = await db.create_request(
        driver_tg_id=callback.from_user.id,
        source_message_id=data["source_message_id"],
        description=data["description"],
        category=data["category"],
        urgency=data["urgency"],
        location=data["location"],
        cargo=data["cargo"],
        photo_urls=photo_urls,
    )
    await state.clear()
    if request is None:
        await progress.edit_text("Эта заявка уже была создана раньше — дубликат не отправляю.")
        return

    if config.dispatcher_chat_id is None:
        await progress.edit_text(
            f"⚠️ Заявка №{request['id']} сохранена, но чат диспетчера не настроен "
            "(DISPATCHER_CHAT_ID в .env)."
        )
        return

    try:
        await bot.send_media_group(
            config.dispatcher_chat_id,
            media=[InputMediaPhoto(media=file_id) for file_id in data["photos"]],
        )
        card = await bot.send_message(
            config.dispatcher_chat_id,
            build_card(request, driver),
            reply_markup=dispatcher_kb(request["id"], request["status"]),
        )
        await db.set_dispatcher_message(request["id"], card.message_id)
    except Exception:
        logger.exception("Не удалось отправить карточку диспетчеру")
        await progress.edit_text(
            f"⚠️ Заявка №{request['id']} сохранена, но не доставлена в чат диспетчера. "
            "Сообщите администратору."
        )
        return

    await progress.edit_text(
        f"✅ Заявка №{request['id']} отправлена диспетчеру. Вам придёт уведомление о статусе."
    )
