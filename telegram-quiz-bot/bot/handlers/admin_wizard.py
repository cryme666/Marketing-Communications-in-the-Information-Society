from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
from bot.keyboards import (
    FSM_CANCEL_HINT,
    admin_menu_keyboard,
    fsm_cancel_keyboard,
    wizard_confirm_keyboard,
    wizard_question_actions_keyboard,
)
from bot.services.auth import AuthService
from bot.states.admin_states import TestWizardStates
from models.item_collection import ItemCollection
from models.test_validator import build_test_preview, validate_test_data

router = Router()


def _default_wizard_data() -> dict:
    return {"questions": []}


@router.callback_query(F.data == "admin:create_test")
async def start_wizard(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    await state.clear()
    await state.set_state(TestWizardStates.test_name)
    await state.set_data(_default_wizard_data())
    await callback.message.edit_text(
        f"Введіть назву нового тесту:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(TestWizardStates.test_name)
async def wizard_test_name(message: Message, state: FSMContext, bot_manager) -> None:
    if not message.text:
        return
    name = message.text.strip()
    if await bot_manager.db.test_name_exists(name):
        await message.answer("Тест з такою назвою вже існує. Введіть іншу назву:")
        return
    await state.update_data(test_name=name)
    await state.set_state(TestWizardStates.time_limit)
    await message.answer(f"Введіть ліміт часу в секундах (мінімум 60):{FSM_CANCEL_HINT}")


@router.message(TestWizardStates.time_limit)
async def wizard_time_limit(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.isdigit():
        await message.answer("Введіть число секунд, наприклад 900:")
        return
    limit = int(message.text)
    if limit < 60:
        await message.answer("Мінімум 60 секунд:")
        return
    await state.update_data(time_limit=limit)
    await state.set_state(TestWizardStates.question_text)
    await message.answer(f"Питання 1: введіть текст питання:{FSM_CANCEL_HINT}")


@router.message(TestWizardStates.question_text)
async def wizard_question_text(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    data = await state.get_data()
    if "test_name" not in data:
        await message.answer("Майстер перервано. Почніть знову через /admin")
        await state.clear()
        return
    q_num = len(data.get("questions", [])) + 1
    await state.update_data(current_question={"id": q_num, "question": message.text.strip()})
    await state.set_state(TestWizardStates.question_options)
    await message.answer(
        f"Питання {q_num}: введіть варіанти через `;`\n"
        "Приклад: Варіант A;Варіант B;Варіант C;Варіант D"
        f"{FSM_CANCEL_HINT}"
    )


@router.message(TestWizardStates.question_options)
async def wizard_question_options(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    options = [part.strip() for part in message.text.split(";") if part.strip()]
    if len(options) < 2:
        await message.answer("Потрібно щонайменше 2 варіанти через `;`:")
        return
    current = (await state.get_data()).get("current_question", {})
    current["options"] = options
    await state.update_data(current_question=current)
    await state.set_state(TestWizardStates.question_answer)
    numbered = "\n".join(f"{i + 1}. {opt}" for i, opt in enumerate(options))
    await message.answer(
        f"Який варіант правильний?\n{numbered}\n\nВведіть номер (1-{len(options)}):{FSM_CANCEL_HINT}"
    )


@router.message(TestWizardStates.question_answer)
async def wizard_question_answer(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.isdigit():
        await message.answer("Введіть номер правильної відповіді:")
        return
    data = await state.get_data()
    current = data.get("current_question", {})
    options = current.get("options", [])
    answer_num = int(message.text)
    if answer_num < 1 or answer_num > len(options):
        await message.answer(f"Номер має бути від 1 до {len(options)}:")
        return

    current["answer"] = answer_num - 1
    questions = data.get("questions", [])
    questions.append(current)
    count = len(questions)

    await state.update_data(questions=questions, current_question=None)
    await state.set_state(TestWizardStates.question_text)

    preview_data = {
        "test_name": data["test_name"],
        "time_limit": data["time_limit"],
        "questions": questions,
    }
    await message.answer(
        f"Питання {count} збережено.\n"
        f"{build_test_preview(preview_data)}\n\n"
        f"Введіть питання {count + 1} або натисніть «Зберегти тест».{FSM_CANCEL_HINT}",
        reply_markup=wizard_question_actions_keyboard(count),
    )


@router.callback_query(F.data == "wizard:finish")
async def wizard_finish(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    data = await state.get_data()
    questions = data.get("questions", [])
    if len(questions) < config.MIN_WIZARD_SAVE_QUESTIONS:
        await callback.answer(
            f"Додайте хоча б {config.MIN_WIZARD_SAVE_QUESTIONS} питання",
            show_alert=True,
        )
        return
    preview_data = {
        "test_name": data["test_name"],
        "time_limit": data["time_limit"],
        "questions": data["questions"],
    }
    await state.set_state(TestWizardStates.confirm)
    await callback.message.edit_text(
        f"Підтвердіть створення тесту:\n\n{build_test_preview(preview_data)}",
        reply_markup=wizard_confirm_keyboard(),
    )


@router.callback_query(F.data == "wizard:save")
async def wizard_save(callback: CallbackQuery, state: FSMContext, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    data = await state.get_data()
    test_data = {
        "test_name": data["test_name"],
        "time_limit": data["time_limit"],
        "questions": data["questions"],
    }
    try:
        validate_test_data(test_data, min_questions=config.MIN_WIZARD_SAVE_QUESTIONS)
        path = bot_manager.db.save_test_yaml(test_data)
        ItemCollection.load_yaml(path, min_questions=config.MIN_WIZARD_SAVE_QUESTIONS)
        await bot_manager.db.upsert_test(test_data["test_name"], test_data["time_limit"])
    except ValueError as exc:
        await callback.message.edit_text(f"Помилка валідації: {exc}")
        return
    await state.clear()
    is_superadmin = await auth.is_superadmin(callback.from_user.id)
    await callback.message.edit_text(
        f"Тест «{test_data['test_name']}» створено ({len(test_data['questions'])} питань).",
        reply_markup=admin_menu_keyboard(is_superadmin),
    )


# wizard:cancel handled by bot/handlers/fsm_cancel.py
