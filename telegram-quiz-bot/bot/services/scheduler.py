from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from aiogram.enums import ParseMode

from bot.bot_manager import BotManager
from bot.keyboards import scheduled_test_keyboard
from bot.services.analytics import build_scheduled_completion_report
from database.db import Database

logger = logging.getLogger(__name__)


async def activate_scheduled_test(
    scheduled_id: int,
    bot: Bot,
    db: Database,
) -> None:
    scheduled = await db.get_scheduled_test(scheduled_id)
    if not scheduled or scheduled.status != "pending":
        return

    await db.activate_scheduled_test(scheduled_id)
    members = await db.get_class_members(scheduled.class_id)

    text = (
        f"Тест «{scheduled.test_name}» розпочався!\n"
        f"Клас: {scheduled.class_name}\n"
        f"Ліміт часу: {scheduled.time_limit // 60} хв.\n\n"
        "Натисніть кнопку нижче, щоб почати."
    )
    for member in members:
        try:
            await bot.send_message(
                int(member.chat_id),
                text,
                reply_markup=scheduled_test_keyboard(scheduled_id),
            )
        except Exception as exc:
            logger.warning("Failed to notify %s: %s", member.chat_id, exc)


async def notify_admin_on_completion(bot: Bot, db: Database, scheduled_id: int) -> None:
    creator_chat_id = await db.get_scheduled_test_creator_chat_id(scheduled_id)
    if not creator_chat_id:
        return

    report = await build_scheduled_completion_report(db, scheduled_id)
    if not report:
        return

    try:
        await bot.send_message(
            int(creator_chat_id),
            report,
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:
        logger.warning(
            "Failed to notify admin %s about scheduled test %s: %s",
            creator_chat_id,
            scheduled_id,
            exc,
        )


async def finish_scheduled_test(bot: Bot, db: Database, scheduled_id: int) -> bool:
    if not await db.complete_scheduled_test(scheduled_id):
        return False
    await notify_admin_on_completion(bot, db, scheduled_id)
    return True


async def complete_expired_sessions(
    bot: Bot,
    db: Database,
    bot_manager: BotManager,
) -> None:
    expired = await db.fetch_expired_active_scheduled()
    for scheduled in expired:
        members = await db.get_class_members(scheduled.class_id)
        for member in members:
            chat_id = int(member.chat_id)
            if bot_manager.has_active_session(chat_id):
                session = bot_manager.sessions.get(chat_id)
                if session and session.scheduled_test_id == scheduled.id:
                    report, _ = await bot_manager.end_test(chat_id, force=True)
                    try:
                        await bot.send_message(
                            chat_id,
                            f"{report}\n\nЧас групового тесту сплив.",
                        )
                    except Exception:
                        pass
        await finish_scheduled_test(bot, db, scheduled.id)


async def complete_early_finished_tests(
    bot: Bot,
    db: Database,
) -> None:
    for scheduled in await db.fetch_active_scheduled_tests():
        total, completed = await db.count_scheduled_participants(scheduled.id)
        if total > 0 and completed >= total:
            await finish_scheduled_test(bot, db, scheduled.id)


async def scheduler_loop(
    bot: Bot,
    db: Database,
    bot_manager: BotManager,
    interval: int = 30,
) -> None:
    while True:
        try:
            due = await db.fetch_due_scheduled_tests()
            for item in due:
                await activate_scheduled_test(item.id, bot, db)

            await complete_expired_sessions(bot, db, bot_manager)
            await complete_early_finished_tests(bot, db)
        except Exception as exc:
            logger.exception("Scheduler error: %s", exc)
        await asyncio.sleep(interval)
