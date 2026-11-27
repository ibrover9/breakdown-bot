from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    name = State()
    phone = State()
    plate = State()


class Report(StatesGroup):
    description = State()  # повторный ввод описания при «Исправить»
    category = State()
    urgency = State()
    location = State()
    cargo = State()
    photos = State()
    confirm = State()
    edit_choice = State()
