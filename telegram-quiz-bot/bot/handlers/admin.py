from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
from bot.keyboards import admin_manage_keyboard, admin_menu_keyboard, fsm_cancel_keyboard, FSM_CANCEL_HINT
from bot.services.analytics import build_admin_analytics
from bot.services.auth import AuthService, require_admin_message
from bot.states.admin_states import AdminManageStates

router = Router()


async def _show_admin_menu(target: Message, auth: AuthService, edit: bool = False) -> None:
    is_superadmin = await auth.is_superadmin(target.chat.id)
    text = "Панель адміністратора"
    markup = admin_menu_keyboard(is_superadmin)
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext, auth: AuthService) -> None:
    if not await require_admin_message(message, auth):
        return
    await state.clear()
    await _show_admin_menu(message, auth)


@router.callback_query(F.data == "admin:menu")
async def on_admin_menu(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    await _show_admin_menu(callback.message, auth, edit=True)


@router.callback_query(F.data == "admin:analytics")
async def on_admin_analytics(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    user = await bot_manager.db.get_user_by_chat_id(str(callback.from_user.id))
    if not user:
        return
    is_superadmin = await auth.is_superadmin(callback.from_user.id)
    report = await build_admin_analytics(bot_manager.db, user[0], is_superadmin)
    await callback.message.edit_text(report, reply_markup=admin_menu_keyboard(is_superadmin))


@router.callback_query(F.data == "admin:manage_admins")
async def on_manage_admins(callback: CallbackQuery, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_superadmin(callback.from_user.id):
        await callback.answer("Лише для superadmin", show_alert=True)
        return
    await callback.message.edit_text(
        "Керування адмінами:",
        reply_markup=admin_manage_keyboard(),
    )


@router.callback_query(F.data == "admin:list_admins")
async def on_list_admins(callback: CallbackQuery, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_superadmin(callback.from_user.id):
        return
    admins = await bot_manager.db.list_admins()
    lines = ["<b>Список адмінів:</b>"]
    for admin in admins:
        name = f"@{admin.username}" if admin.username else admin.chat_id
        lines.append(f"• {name} — {admin.role}")
    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=admin_manage_keyboard(),
    )


@router.callback_query(F.data == "admin:add_admin")
async def on_add_admin(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_superadmin(callback.from_user.id):
        return
    await state.set_state(AdminManageStates.add_admin)
    await callback.message.edit_text(
        f"Введіть @username нового адміна:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.callback_query(F.data == "admin:remove_admin")
async def on_remove_admin(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_superadmin(callback.from_user.id):
        return
    await state.set_state(AdminManageStates.remove_admin)
    await callback.message.edit_text(
        f"Введіть @username адміна для зняття ролі:{FSM_CANCEL_HINT}",
        reply_markup=fsm_cancel_keyboard(),
    )


@router.message(AdminManageStates.add_admin)
async def process_add_admin(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if message.from_user is None or not message.text:
        return
    if not await auth.is_superadmin(message.from_user.id):
        return
    granter = await bot_manager.db.get_user_by_chat_id(str(message.from_user.id))
    if not granter:
        return
    result = await bot_manager.db.grant_admin(message.text.strip(), granter[0])
    await state.clear()
    if result:
        await message.answer(f"Користувача @{result} додано як admin.")
    else:
        await message.answer(
            "Користувача не знайдено. Попросіть його написати /start боту."
        )


@router.message(AdminManageStates.remove_admin)
async def process_remove_admin(message: Message, state: FSMContext, auth: AuthService, bot_manager) -> None:
    if message.from_user is None or not message.text:
        return
    if not await auth.is_superadmin(message.from_user.id):
        return
    result = await bot_manager.db.revoke_admin(message.text.strip(), config.SUPERADMIN_CHAT_IDS)
    await state.clear()
    if result == "protected":
        await message.answer("Цього адміна не можна зняти (superadmin з .env).")
    elif result:
        await message.answer(f"Роль admin знято з @{result}.")
    else:
        await message.answer("Користувача не знайдено.")
