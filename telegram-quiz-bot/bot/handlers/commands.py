from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.bot_manager import BotManager
from bot.keyboards import main_menu_keyboard, scheduled_list_keyboard, test_list_keyboard
from bot.services.auth import AuthService

router = Router()


def _format_question(payload) -> str:
    return (
        f"Питання {payload.question_number}/{payload.total_questions}\n\n"
        f"{payload.text}"
    )


async def _send_test_list(message: Message, bot_manager: BotManager) -> None:
    text, tests, scheduled = await bot_manager.choose_test(message.chat.id)
    if scheduled:
        await message.answer(text, reply_markup=scheduled_list_keyboard(scheduled))
        return
    if not tests:
        await message.answer(text, reply_markup=main_menu_keyboard())
        return
    await message.answer(text, reply_markup=test_list_keyboard(tests))


async def _send_results(message: Message, bot_manager: BotManager) -> None:
    text = await bot_manager.show_results(message.chat.id)
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(Command("start"))
async def cmd_start(message: Message, bot_manager: BotManager, auth: AuthService) -> None:
    username = message.from_user.username if message.from_user else None
    text, _ = await bot_manager.start(message.chat.id, username)
    markup = main_menu_keyboard()
    if message.from_user and await auth.is_admin(message.from_user.id):
        text += "\n\nУ вас є доступ до /admin\n/cancel — скасувати поточний процес"
    await message.answer(text, reply_markup=markup)


@router.message(Command("choose_test"))
async def cmd_choose_test(message: Message, bot_manager: BotManager) -> None:
    await _send_test_list(message, bot_manager)


@router.message(Command("results"))
async def cmd_results(message: Message, bot_manager: BotManager) -> None:
    await _send_results(message, bot_manager)
