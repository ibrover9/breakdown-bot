import re
from html import escape

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove

from app.db import Database
from app.keyboards import contact_kb
from app.states import Registration

router = Router(name="registration")
router.message.filter(F.chat.type == "private")

HOW_TO_REPORT = (
    "Опишите поломку одним сообщением — например: "
    "«Пробил колесо на М3, 240 км, фура гружёная». Можно сразу приложить фото."
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    driver = await db.get_driver(message.from_user.id)
    if driver:
        await message.answer(
            f"Вы уже зарегистрированы: {escape(driver['name'])}, {escape(driver['plate'])}.\n\n"
            + HOW_TO_REPORT
        )
        return
    await message.answer(
        "👋 Это бот приёма заявок о поломках.\nДавайте зарегистрируемся. Как вас зовут?"
    )
    await state.set_state(Registration.name)


@router.message(Registration.name, F.text)
async def reg_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Напишите имя текстом, хотя бы пару букв.")
        return
    await state.update_data(name=name)
    await message.answer(
        "Телефон: нажмите кнопку «Поделиться контактом» или введите номер вручную.",
        reply_markup=contact_kb(),
    )
    await state.set_state(Registration.phone)


@router.message(Registration.phone, F.contact | F.text)
async def reg_phone(message: Message, state: FSMContext) -> None:
    phone = message.contact.phone_number if message.contact else message.text.strip()
    digits = re.sub(r"\D", "", phone)
    if not 10 <= len(digits) <= 15:
        await message.answer("Не похоже на номер телефона. Попробуйте ещё раз.")
        return
    await state.update_data(phone=phone)
    await message.answer(
        "Госномер ТС (например: А123ВС 777):", reply_markup=ReplyKeyboardRemove()
    )
    await state.set_state(Registration.plate)


@router.message(Registration.plate, F.text)
async def reg_plate(message: Message, state: FSMContext, db: Database) -> None:
    plate = re.sub(r"\s", "", message.text).upper()
    if not 4 <= len(plate) <= 12:
        await message.answer("Не похоже на госномер. Пример: А123ВС777.")
        return
    data = await state.get_data()
    await db.save_driver(message.from_user.id, data["name"], data["phone"], plate)
    await state.clear()
    await message.answer("✅ Регистрация завершена!\n\n" + HOW_TO_REPORT)
