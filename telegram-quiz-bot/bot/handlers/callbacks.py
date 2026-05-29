from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from bot.bot_manager import BotManager
from bot.handlers.commands import _format_question
from bot.keyboards import (
    answer_keyboard,
    finish_keyboard,
    main_menu_keyboard,
    scheduled_list_keyboard,
    test_list_keyboard,
)
from bot.services.giphy import GiphyService

router = Router()


async def _send_question(callback: CallbackQuery, payload) -> None:
    if callback.message is None:
        return
    await callback.message.answer(
        _format_question(payload),
        reply_markup=answer_keyboard(payload.question_id, payload.options),
    )


@router.callback_query(F.data == "menu:home")
async def on_home(callback: CallbackQuery, state: FSMContext, bot_manager: BotManager) -> None:
    await callback.answer()
    if callback.message is None:
        return
    await state.clear()
    text, _ = await bot_manager.start(
        callback.message.chat.id,
        callback.from_user.username if callback.from_user else None,
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())


@router.callback_query(F.data == "menu:choose_test")
async def on_choose_test(callback: CallbackQuery, bot_manager: BotManager) -> None:
    await callback.answer()
    if callback.message is None:
        return
    text, tests, scheduled = await bot_manager.choose_test(callback.message.chat.id)
    if scheduled:
        await callback.message.edit_text(text, reply_markup=scheduled_list_keyboard(scheduled))
        return
    if not tests:
        await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
        return
    await callback.message.edit_text(text, reply_markup=test_list_keyboard(tests))


@router.callback_query(F.data == "menu:results")
async def on_results(callback: CallbackQuery, bot_manager: BotManager) -> None:
    await callback.answer()
    if callback.message is None:
        return
    text = await bot_manager.show_results(callback.message.chat.id)
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())


@router.callback_query(F.data.startswith("scheduled:"))
async def on_scheduled_test(callback: CallbackQuery, bot_manager: BotManager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or callback.from_user is None:
        return
    scheduled_id = int(callback.data.split(":")[1])
    username = callback.from_user.username
    user_id = await bot_manager.db.upsert_user(str(callback.message.chat.id), username)
    intro, question = await bot_manager.begin_scheduled_test(
        callback.message.chat.id, scheduled_id, user_id
    )
    await callback.message.edit_text(intro)
    if question:
        await _send_question(callback, question)


@router.callback_query(F.data.startswith("test:"))
async def on_test_selected(callback: CallbackQuery, bot_manager: BotManager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return

    test_name = callback.data.removeprefix("test:")
    username = callback.from_user.username if callback.from_user else None
    user_id = await bot_manager.db.upsert_user(str(callback.message.chat.id), username)

    if test_name.isdigit():
        test_info = await bot_manager.db.get_test_by_id(int(test_name))
        if test_info is None:
            await callback.message.answer("Тест не знайдено.", reply_markup=main_menu_keyboard())
            return
        test_name = test_info[0]

    intro, question = await bot_manager.begin_test(callback.message.chat.id, test_name, user_id)
    await callback.message.edit_text(intro)
    if question:
        await _send_question(callback, question)


@router.callback_query(F.data.startswith("answer:"))
async def on_answer(
    callback: CallbackQuery,
    bot_manager: BotManager,
    giphy: GiphyService,
) -> None:
    if callback.message is None or callback.data is None:
        return

    _, question_id_raw, option_index_raw = callback.data.split(":", maxsplit=2)
    result = await bot_manager.process_answer(
        callback.message.chat.id,
        int(question_id_raw),
        int(option_index_raw),
    )

    if result.feedback and result.finished:
        await callback.answer("Тест завершено")
        await callback.message.answer(result.feedback, reply_markup=finish_keyboard())
        giphy.reset_correct_counter(callback.message.chat.id)
        await giphy.maybe_send(
            callback.bot,
            callback.message.chat.id,
            "finish",
            score_percent=result.score_percent,
        )
        return

    if result.feedback and result.next_question is None and not result.finished:
        await callback.answer(result.feedback, show_alert=True)
        return

    await callback.answer(result.feedback or "Збережено")
    if result.is_correct:
        await giphy.maybe_send(callback.bot, callback.message.chat.id, "correct")
    if result.next_question:
        await _send_question(callback, result.next_question)
