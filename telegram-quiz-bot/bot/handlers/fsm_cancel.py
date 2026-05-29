from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import admin_menu_keyboard, main_menu_keyboard
from bot.services.auth import AuthService

router = Router()

CANCEL_TEXTS = {"скасувати", "cancel", "/cancel"}


async def cancel_fsm_message(message: Message, state: FSMContext, auth: AuthService) -> None:
    current = await state.get_state()
    if not current:
        await message.answer("Немає активного процесу для скасування.")
        return

    await state.clear()
    chat_id = message.chat.id
    if await auth.is_admin(chat_id):
        is_superadmin = await auth.is_superadmin(chat_id)
        await message.answer(
            "Процес скасовано.",
            reply_markup=admin_menu_keyboard(is_superadmin),
        )
    else:
        await message.answer("Процес скасовано.", reply_markup=main_menu_keyboard())


async def cancel_fsm_callback(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    if callback.message is None or callback.from_user is None:
        return

    current = await state.get_state()
    if not current:
        await callback.answer("Немає активного процесу", show_alert=True)
        return

    await state.clear()
    chat_id = callback.from_user.id
    if await auth.is_admin(chat_id):
        is_superadmin = await auth.is_superadmin(chat_id)
        await callback.message.edit_text(
            "Процес скасовано.",
            reply_markup=admin_menu_keyboard(is_superadmin),
        )
    else:
        await callback.message.edit_text(
            "Процес скасовано.",
            reply_markup=main_menu_keyboard(),
        )
    await callback.answer()


@router.message(Command("cancel"))
@router.message(StateFilter("*"), F.text.casefold().in_(CANCEL_TEXTS))
async def cmd_cancel(message: Message, state: FSMContext, auth: AuthService) -> None:
    await cancel_fsm_message(message, state, auth)


@router.callback_query(F.data.in_({"fsm:cancel", "wizard:cancel"}))
async def on_fsm_cancel(callback: CallbackQuery, state: FSMContext, auth: AuthService) -> None:
    await cancel_fsm_callback(callback, state, auth)
