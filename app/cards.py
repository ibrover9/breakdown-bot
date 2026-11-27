"""Текст карточки заявки для чата диспетчера."""

from html import escape

STATUS_LABELS = {
    "new": "🆕 Новая",
    "accepted": "👌 Принята диспетчером",
    "dispatched": "🚑 Помощь выехала",
}


def build_card(request: dict, driver: dict) -> str:
    return (
        f"🔧 <b>Заявка №{request['id']}</b>\n\n"
        f"👤 {escape(driver['name'])}, {escape(driver['phone'])}\n"
        f"🚛 {escape(driver['plate'])}\n\n"
        f"📝 {escape(request['description'])}\n\n"
        f"Категория: <b>{escape(request['category'])}</b>\n"
        f"Срочность: <b>{escape(request['urgency'])}</b>\n"
        f"Место: {escape(request['location'])}\n"
        f"Груз: {escape(request['cargo'])}\n\n"
        f"Статус: <b>{STATUS_LABELS[request['status']]}</b>"
    )
