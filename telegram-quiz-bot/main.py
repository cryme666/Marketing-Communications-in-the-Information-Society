import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

import config
from bot.bot_manager import BotManager
from bot.handlers import admin, admin_classes, admin_schedule, admin_tests, admin_wizard, callbacks, commands, fsm_cancel
from bot.middleware import BotManagerMiddleware
from bot.services.auth import AuthService
from bot.services.giphy import GiphyService
from bot.services.scheduler import scheduler_loop
from database.db import Database

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
logger = logging.getLogger(__name__)


async def main() -> None:
    if not config.BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and add your token.")

    db = Database()
    await db.init_db()
    await db.sync_superadmins(config.SUPERADMIN_CHAT_IDS)
    await db.sync_tests_from_yaml(config.TESTS_DIR)

    bot_manager = BotManager(db)
    auth = AuthService(db)
    giphy = GiphyService()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(BotManagerMiddleware(bot_manager, auth, giphy))

    dp.include_router(commands.router)
    dp.include_router(fsm_cancel.router)
    dp.include_router(admin.router)
    dp.include_router(admin_tests.router)
    dp.include_router(admin_wizard.router)
    dp.include_router(admin_classes.router)
    dp.include_router(admin_schedule.router)
    dp.include_router(callbacks.router)

    asyncio.create_task(scheduler_loop(bot, db, bot_manager))

    logger.info("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
