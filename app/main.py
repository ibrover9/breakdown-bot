import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.ai import BreakdownParser
from app.config import load_config
from app.db import Database
from app.handlers import (
    common_router,
    dispatcher_router,
    fallback_router,
    registration_router,
    report_router,
)
from app.middlewares import AlbumMiddleware


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    config = load_config()
    if config.dispatcher_chat_id is None:
        logging.warning(
            "DISPATCHER_CHAT_ID не задан: заявки будут сохраняться, но карточки "
            "диспетчеру не отправятся. Добавьте бота в группу, отправьте туда /chatid "
            "и впишите ID в .env."
        )

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    db = await Database.connect(config.supabase_url, config.supabase_service_key)
    await db.ensure_bucket()
    parser = BreakdownParser(config.openai_api_key, config.openai_model)

    dp = Dispatcher()
    dp["db"] = db
    dp["parser"] = parser
    dp["config"] = config
    dp.message.outer_middleware(AlbumMiddleware())
    dp.include_routers(
        common_router, registration_router, dispatcher_router, report_router, fallback_router
    )

    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Бот запущен (long polling)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
