from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import (
    FSM_CANCEL_HINT,
    admin_menu_keyboard,
    admin_pick_question_keyboard,
    admin_question_edit_keyboard,
    admin_questions_page_keyboard,
    admin_test_edit_keyboard,
    admin_test_view_keyboard,
    admin_tests_list_keyboard,
    fsm_cancel_keyboard,
)
from bot.services.auth import AuthService
from bot.services.test_storage import (
    add_question_to_test,
    aload_test_by_id,
    async_persist_test,
    delete_question,
    find_question,
    format_question_detail,
    format_questions_page,
    format_test_overview,
    questions_page_count,
)
from bot.states.admin_states import TestEditStates

router = Router()


async def _require_admin(callback_or_message, auth: AuthService) -> bool:
    user = getattr(callback_or_message, "from_user", None)
    if user is None:
        return False
    return await auth.is_admin(user.id)


@router.callback_query(F.data == "admin:tests")
async def list_tests(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or not await _require_admin(callback, auth):
        return
    tests = await bot_manager.db.get_all_tests()
    text = "Оберіть тест для перегляду:" if tests else "Тестів ще немає."
    await callback.message.edit_text(text, reply_markup=admin_tests_list_keyboard(tests))


@router.callback_query(F.data.startswith("admtest:view:"))
async def view_test(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    test_id = int(callback.data.split(":")[2])
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    await callback.message.edit_text(
        format_test_overview(test_data),
        reply_markup=admin_test_view_keyboard(test_id),
    )


@router.callback_query(F.data.startswith("admtest:questions:"))
async def view_questions(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, page_raw = callback.data.split(":", maxsplit=3)
    test_id = int(test_id_raw)
    page = int(page_raw)
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    total_pages = questions_page_count(test_data)
    await callback.message.edit_text(
        format_questions_page(test_data, page),
        reply_markup=admin_questions_page_keyboard(test_id, page, total_pages),
    )


@router.callback_query(F.data.startswith("admtest:edit:"))
async def edit_menu(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    test_id = int(callback.data.split(":")[2])
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    await callback.message.edit_text(
        f"Редагування тесту:\n\n{format_test_overview(test_data)}",
        reply_markup=admin_test_edit_keyboard(test_id),
    )


@router.callback_query(F.data.startswith("admtest:time:"))
async def edit_time_start(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    test_id = int(callback.data.split(":")[2])
    await state.set_state(TestEditStates.edit_time_limit)
    await state.update_data(test_id=test_id)
    await callback.message.edit_text(
        f"Введіть новий ліміт часу в секундах (мін. 60):{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestEditStates.edit_time_limit)
async def edit_time_save(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or message.from_user is None or not await auth.is_admin(message.from_user.id):
        return
    if not message.text.isdigit() or int(message.text) < 60:
        await message.answer("Введіть число не менше 60:")
        return
    data = await state.get_data()
    test_id = data.get("test_id")
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await state.clear()
        await message.answer("Тест не знайдено.")
        return
    test_data["time_limit"] = int(message.text)
    await async_persist_test(bot_manager.db, test_data)
    await state.clear()
    await message.answer(
        f"Ліміт часу оновлено: {test_data['time_limit']} сек.",
        reply_markup=admin_test_edit_keyboard(test_id),
    )


@router.callback_query(F.data.startswith("admtest:pickq:"))
async def pick_question(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, page_raw = callback.data.split(":", maxsplit=3)
    test_id = int(test_id_raw)
    page = int(page_raw)
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    if not test_data.get("questions"):
        await callback.message.edit_text(
            "У тесті немає питань для редагування.",
            reply_markup=admin_test_edit_keyboard(test_id),
        )
        return
    await callback.message.edit_text(
        "Оберіть питання для редагування:",
        reply_markup=admin_pick_question_keyboard(test_id, test_data, page),
    )


@router.callback_query(F.data.startswith("admtest:q:"))
async def view_question(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, qid_raw = callback.data.split(":", maxsplit=3)
    test_id = int(test_id_raw)
    question_id = int(qid_raw)
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    question = find_question(test_data, question_id)
    if not question:
        await callback.message.edit_text("Питання не знайдено.")
        return
    await callback.message.edit_text(
        format_question_detail(question),
        reply_markup=admin_question_edit_keyboard(test_id, question_id),
    )


@router.callback_query(F.data.startswith("admtest:addq:"))
async def add_question_start(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    test_id = int(callback.data.split(":")[2])
    await state.set_state(TestEditStates.add_question_text)
    await state.update_data(test_id=test_id)
    await callback.message.edit_text(
        f"Введіть текст нового питання:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestEditStates.add_question_text)
async def add_question_text(message: Message, state: FSMContext, auth: AuthService) -> None:
    if not message.text or message.from_user is None or not await auth.is_admin(message.from_user.id):
        return
    await state.update_data(new_question_text=message.text.strip())
    await state.set_state(TestEditStates.add_question_options)
    await message.answer(
        "Введіть варіанти через `;`:" + FSM_CANCEL_HINT
    )


@router.message(TestEditStates.add_question_options)
async def add_question_options(message: Message, state: FSMContext, auth: AuthService) -> None:
    if not message.text or message.from_user is None or not await auth.is_admin(message.from_user.id):
        return
    options = [p.strip() for p in message.text.split(";") if p.strip()]
    if len(options) < 2:
        await message.answer("Потрібно щонайменше 2 варіанти через `;`:")
        return
    await state.update_data(new_question_options=options)
    await state.set_state(TestEditStates.add_question_answer)
    numbered = "\n".join(f"{i + 1}. {o}" for i, o in enumerate(options))
    await message.answer(f"Номер правильної відповіді (1-{len(options)}):\n{numbered}")


@router.message(TestEditStates.add_question_answer)
async def add_question_answer(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or not message.text.isdigit() or message.from_user is None:
        return
    if not await auth.is_admin(message.from_user.id):
        return
    data = await state.get_data()
    test_id = data["test_id"]
    options = data["new_question_options"]
    answer_num = int(message.text)
    if answer_num < 1 or answer_num > len(options):
        await message.answer(f"Номер має бути від 1 до {len(options)}:")
        return
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await state.clear()
        await message.answer("Тест не знайдено.")
        return
    add_question_to_test(
        test_data,
        {
            "question": data["new_question_text"],
            "options": options,
            "answer": answer_num - 1,
        },
    )
    await async_persist_test(bot_manager.db, test_data)
    await state.clear()
    await message.answer(
        f"Питання додано. Загалом: {len(test_data['questions'])}.",
        reply_markup=admin_test_edit_keyboard(test_id),
    )


@router.callback_query(F.data.startswith("admtest:eqtext:"))
async def edit_q_text_start(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, qid_raw = callback.data.split(":", maxsplit=3)
    await state.set_state(TestEditStates.edit_question_text)
    await state.update_data(test_id=int(test_id_raw), question_id=int(qid_raw))
    await callback.message.edit_text(
        f"Введіть новий текст питання:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestEditStates.edit_question_text)
async def edit_q_text_save(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or message.from_user is None or not await auth.is_admin(message.from_user.id):
        return
    data = await state.get_data()
    test_data = await aload_test_by_id(bot_manager.db, data["test_id"])
    question = find_question(test_data, data["question_id"]) if test_data else None
    if not question:
        await state.clear()
        await message.answer("Питання не знайдено.")
        return
    question["question"] = message.text.strip()
    await async_persist_test(bot_manager.db, test_data)
    test_id = data["test_id"]
    question_id = data["question_id"]
    await state.clear()
    await message.answer(
        "Текст питання оновлено.",
        reply_markup=admin_question_edit_keyboard(test_id, question_id),
    )


@router.callback_query(F.data.startswith("admtest:eqopts:"))
async def edit_q_opts_start(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, qid_raw = callback.data.split(":", maxsplit=3)
    await state.set_state(TestEditStates.edit_question_options)
    await state.update_data(test_id=int(test_id_raw), question_id=int(qid_raw))
    await callback.message.edit_text(
        f"Введіть нові варіанти через `;`:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestEditStates.edit_question_options)
async def edit_q_opts_save(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or message.from_user is None or not await auth.is_admin(message.from_user.id):
        return
    options = [p.strip() for p in message.text.split(";") if p.strip()]
    if len(options) < 2:
        await message.answer("Потрібно щонайменше 2 варіанти:")
        return
    data = await state.get_data()
    test_data = await aload_test_by_id(bot_manager.db, data["test_id"])
    question = find_question(test_data, data["question_id"]) if test_data else None
    if not question:
        await state.clear()
        await message.answer("Питання не знайдено.")
        return
    old_answer_index = question.get("answer", 0)
    old_options = question.get("options", [])
    old_answer_text = old_options[old_answer_index] if old_options else None
    question["options"] = options
    if old_answer_text in options:
        question["answer"] = options.index(old_answer_text)
    else:
        question["answer"] = 0
    await async_persist_test(bot_manager.db, test_data)
    test_id = data["test_id"]
    question_id = data["question_id"]
    await state.clear()
    await message.answer(
        "Варіанти оновлено.",
        reply_markup=admin_question_edit_keyboard(test_id, question_id),
    )


@router.callback_query(F.data.startswith("admtest:eqans:"))
async def edit_q_ans_start(callback: CallbackQuery, state: FSMContext, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, qid_raw = callback.data.split(":", maxsplit=3)
    test_id = int(test_id_raw)
    question_id = int(qid_raw)
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    question = find_question(test_data, question_id) if test_data else None
    if not question:
        await callback.message.edit_text("Питання не знайдено.")
        return
    numbered = "\n".join(f"{i + 1}. {o}" for i, o in enumerate(question["options"]))
    await state.set_state(TestEditStates.edit_question_answer)
    await state.update_data(test_id=test_id, question_id=question_id)
    await callback.message.edit_text(
        f"Введіть номер правильної відповіді:\n{numbered}{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestEditStates.edit_question_answer)
async def edit_q_ans_save(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or not message.text.isdigit() or message.from_user is None:
        return
    if not await auth.is_admin(message.from_user.id):
        return
    data = await state.get_data()
    test_data = await aload_test_by_id(bot_manager.db, data["test_id"])
    question = find_question(test_data, data["question_id"]) if test_data else None
    if not question:
        await state.clear()
        await message.answer("Питання не знайдено.")
        return
    answer_num = int(message.text)
    if answer_num < 1 or answer_num > len(question["options"]):
        await message.answer(f"Номер має бути від 1 до {len(question['options'])}:")
        return
    question["answer"] = answer_num - 1
    await async_persist_test(bot_manager.db, test_data)
    test_id = data["test_id"]
    question_id = data["question_id"]
    await state.clear()
    await message.answer(
        "Правильну відповідь оновлено.",
        reply_markup=admin_question_edit_keyboard(test_id, question_id),
    )


@router.callback_query(F.data.startswith("admtest:delq:"))
async def delete_q(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None or not await _require_admin(callback, auth):
        return
    _, _, test_id_raw, qid_raw = callback.data.split(":", maxsplit=3)
    test_id = int(test_id_raw)
    question_id = int(qid_raw)
    test_data = await aload_test_by_id(bot_manager.db, test_id)
    if not test_data:
        await callback.message.edit_text("Тест не знайдено.")
        return
    if len(test_data.get("questions", [])) <= 1:
        await callback.answer("Має лишитись хоча б 1 питання", show_alert=True)
        return
    if not delete_question(test_data, question_id):
        await callback.message.edit_text("Питання не знайдено.")
        return
    await async_persist_test(bot_manager.db, test_data)
    await callback.message.edit_text(
        f"Питання #{question_id} видалено. Залишилось: {len(test_data['questions'])}.",
        reply_markup=admin_test_edit_keyboard(test_id),
    )
