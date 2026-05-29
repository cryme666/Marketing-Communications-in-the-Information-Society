from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import FSM_CANCEL_HINT, class_detail_keyboard, classes_keyboard, fsm_cancel_keyboard
from bot.services.auth import AuthService
from bot.states.admin_states import ClassStates

router = Router()


async def _get_admin_context(message_or_callback, bot_manager, auth):
    user_obj = message_or_callback.from_user
    if user_obj is None:
        return None, False, None
    user = await bot_manager.db.get_user_by_chat_id(str(user_obj.id))
    if not user:
        return None, False, None
    is_superadmin = await auth.is_superadmin(user_obj.id)
    return user[0], is_superadmin, user_obj


@router.callback_query(F.data == "admin:classes")
async def on_classes(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None:
        return
    user_id, is_superadmin, _ = await _get_admin_context(callback, bot_manager, auth)
    if user_id is None or not await auth.is_admin(callback.from_user.id):
        return
    classes = await bot_manager.db.get_classes_for_admin(user_id, is_superadmin)
    text = "Ваші класи:" if classes else "Класів ще немає."
    await callback.message.edit_text(text, reply_markup=classes_keyboard(classes))


@router.callback_query(F.data == "class:create")
async def on_class_create(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    await state.set_state(ClassStates.create_name)
    await callback.message.edit_text(
        f"Введіть назву нового класу:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(ClassStates.create_name)
async def process_class_create(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or message.from_user is None:
        return
    if not await auth.is_admin(message.from_user.id):
        return
    user = await bot_manager.db.get_user_by_chat_id(str(message.from_user.id))
    if not user:
        return
    class_id = await bot_manager.db.create_class(message.text.strip(), user[0])
    await state.clear()
    if class_id is None:
        await message.answer("Клас з такою назвою вже існує.")
        return
    await message.answer(f"Клас «{message.text.strip()}» створено.")


@router.callback_query(F.data.startswith("class:") & ~F.data.startswith("class:add:") & ~F.data.startswith("class:remove:") & ~F.data.startswith("class:list:"))
async def on_class_detail(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    if callback.data == "class:create":
        return
    class_id = int(callback.data.split(":")[1])
    cls = await bot_manager.db.get_class_by_id(class_id)
    if cls is None:
        await callback.message.edit_text("Клас не знайдено.")
        return
    await callback.message.edit_text(
        f"Клас: {cls.name}\nУчнів: {cls.member_count}",
        reply_markup=class_detail_keyboard(class_id),
    )


@router.callback_query(F.data.startswith("class:add:"))
async def on_class_add_member(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    class_id = int(callback.data.split(":")[2])
    await state.set_state(ClassStates.add_member)
    await state.update_data(class_id=class_id)
    await callback.message.edit_text(
        f"Введіть @username учня для додавання:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(ClassStates.add_member)
async def process_add_member(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text or message.from_user is None:
        return
    if not await auth.is_admin(message.from_user.id):
        return
    data = await state.get_data()
    class_id = data.get("class_id")
    if not class_id:
        await state.clear()
        return
    admin = await bot_manager.db.get_user_by_chat_id(str(message.from_user.id))
    student = await bot_manager.db.get_user_by_username(message.text.strip())
    await state.clear()
    if not student:
        await message.answer("Користувача не знайдено. Попросіть учня написати /start боту.")
        return
    added = await bot_manager.db.add_class_member(class_id, student[0], admin[0])
    if added:
        await message.answer(f"Учня @{message.text.strip().lstrip('@')} додано до класу.")
    else:
        await message.answer("Учень уже в класі.")


@router.callback_query(F.data.startswith("class:remove:"))
async def on_class_remove_member(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    class_id = int(callback.data.split(":")[2])
    await state.set_state(ClassStates.remove_member)
    await state.update_data(class_id=class_id)
    await callback.message.edit_text(
        f"Введіть @username учня для видалення:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(ClassStates.remove_member)
async def process_remove_member(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if not message.text:
        return
    data = await state.get_data()
    class_id = data.get("class_id")
    if not class_id:
        await state.clear()
        return
    student = await bot_manager.db.get_user_by_username(message.text.strip())
    await state.clear()
    if not student:
        await message.answer("Користувача не знайдено.")
        return
    await bot_manager.db.remove_class_member(class_id, student[0])
    await message.answer(f"Учня @{message.text.strip().lstrip('@')} видалено з класу.")


@router.callback_query(F.data.startswith("class:list:"))
async def on_class_list_members(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    class_id = int(callback.data.split(":")[2])
    members = await bot_manager.db.get_class_members(class_id)
    if not members:
        text = "У класі ще немає учнів."
    else:
        lines = ["<b>Учні класу:</b>"]
        for member in members:
            name = f"@{member.username}" if member.username else member.chat_id
            lines.append(f"• {name}")
        text = "\n".join(lines)
    await callback.message.edit_text(text, reply_markup=class_detail_keyboard(class_id))
