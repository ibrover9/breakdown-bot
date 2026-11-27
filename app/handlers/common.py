from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

router = Router(name="common")


@router.message(Command("chatid"))
async def cmd_chatid(message: Message) -> None:
    """Работает и в группе: так узнаём DISPATCHER_CHAT_ID."""
    await message.reply(f"ID этого чата: <code>{message.chat.id}</code>")


@router.message(Command("cancel"), F.chat.type == "private")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Ок, всё отменил. Когда будете готовы — опишите поломку одним сообщением.",
        reply_markup=ReplyKeyboardRemove(),
    )


fallback_router = Router(name="fallback")


@fallback_router.callback_query()
async def stale_callback(callback: CallbackQuery) -> None:
    """Нажатия на устаревшие кнопки (после /cancel, отправки заявки и т.п.)."""
    await callback.answer("Эта кнопка уже неактуальна")
