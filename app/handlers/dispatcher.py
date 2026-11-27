import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from app.cards import build_card
from app.db import Database
from app.keyboards import dispatcher_kb

logger = logging.getLogger(__name__)

router = Router(name="dispatcher")

# какой статус из какого можно установить
TRANSITIONS = {"accepted": {"new"}, "dispatched": {"new", "accepted"}}

DRIVER_NOTIFICATIONS = {
    "accepted": "👌 Диспетчер принял вашу заявку №{id}.",
    "dispatched": "🚑 Помощь по заявке №{id} выехала!",
}


@router.callback_query(F.data.startswith("status:"))
async def change_status(callback: CallbackQuery, db: Database, bot: Bot) -> None:
    try:
        _, raw_id, new_status = callback.data.split(":")
        request_id = int(raw_id)
    except ValueError:
        await callback.answer("Некорректная кнопка")
        return
    if new_status not in TRANSITIONS:
        await callback.answer("Некорректная кнопка")
        return

    request = await db.get_request(request_id)
    if request is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    if request["status"] == new_status:
        await callback.answer("Уже отмечено")
        return
    if request["status"] not in TRANSITIONS[new_status]:
        await callback.answer("Статус уже дальше по цепочке")
        return

    await db.set_status(request_id, new_status)
    request["status"] = new_status

    driver = await db.get_driver(request["driver_tg_id"])
    try:
        await callback.message.edit_text(
            build_card(request, driver),
            reply_markup=dispatcher_kb(request_id, new_status),
        )
    except TelegramBadRequest:
        pass  # карточку уже обновили параллельным нажатием

    try:
        await bot.send_message(
            request["driver_tg_id"], DRIVER_NOTIFICATIONS[new_status].format(id=request_id)
        )
    except Exception:
        logger.exception("Не удалось уведомить водителя %s", request["driver_tg_id"])

    await callback.answer("✅ Статус обновлён")
