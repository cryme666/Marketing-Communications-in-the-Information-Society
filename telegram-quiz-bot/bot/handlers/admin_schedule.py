from datetime import datetime

import pytz
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
from bot.keyboards import FSM_CANCEL_HINT, admin_menu_keyboard, pick_class_keyboard, pick_test_keyboard, schedule_confirm_keyboard
from bot.services.auth import AuthService
from bot.states.admin_states import ScheduleStates

router = Router()


def _tz():
    return pytz.timezone(config.TIMEZONE)


@router.callback_query(F.data == "admin:schedule")
async def start_schedule(callback: CallbackQuery, state: FSMContext, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    user = await bot_manager.db.get_user_by_chat_id(str(callback.from_user.id))
    if not user:
        return
    is_superadmin = await auth.is_superadmin(callback.from_user.id)
    classes = await bot_manager.db.get_classes_for_admin(user[0], is_superadmin)
    if not classes:
        await callback.message.edit_text(
            "Спочатку створіть клас.",
            reply_markup=admin_menu_keyboard(is_superadmin),
        )
        return
    await state.clear()
    await state.set_state(ScheduleStates.pick_class)
    await callback.message.edit_text("Оберіть клас:", reply_markup=pick_class_keyboard(classes))


@router.callback_query(F.data.startswith("sched_class:"))
async def schedule_pick_class(callback: CallbackQuery, state: FSMContext, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    class_id = int(callback.data.split(":")[1])
    await state.update_data(class_id=class_id)
    tests = await bot_manager.db.get_all_tests()
    await state.set_state(ScheduleStates.pick_test)
    await callback.message.edit_text("Оберіть тест:", reply_markup=pick_test_keyboard(tests))


@router.callback_query(F.data.startswith("sched_test:"))
async def schedule_pick_test(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if callback.message is None or callback.data is None:
        return
    test_id = int(callback.data.split(":")[1])
    await state.update_data(test_id=test_id)
    await state.set_state(ScheduleStates.pick_date)
    await callback.message.edit_text(
        f"Введіть дату у форматі ДД.ММ.РРРР ({config.TIMEZONE}):{FSM_CANCEL_HINT}"
    )


@router.message(ScheduleStates.pick_date)
async def schedule_pick_date(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    try:
        datetime.strptime(message.text.strip(), "%d.%m.%Y")
    except ValueError:
        await message.answer("Невірний формат. Приклад: 29.05.2026")
        return
    await state.update_data(date=message.text.strip())
    await state.set_state(ScheduleStates.pick_time)
    await message.answer(f"Введіть час у форматі ГГ:ХХ ({config.TIMEZONE}):{FSM_CANCEL_HINT}")


@router.message(ScheduleStates.pick_time)
async def schedule_pick_time(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    data = await state.get_data()
    try:
        dt = datetime.strptime(f"{data['date']} {message.text.strip()}", "%d.%m.%Y %H:%M")
        localized = _tz().localize(dt)
        if localized <= datetime.now(_tz()):
            await message.answer("Час має бути в майбутньому.")
            return
    except ValueError:
        await message.answer("Невірний формат. Приклад: 14:30")
        return
    await state.update_data(time=message.text.strip(), scheduled_at=localized.astimezone(pytz.UTC).isoformat())
    await state.set_state(ScheduleStates.confirm)
    await message.answer(
        f"Підтвердіть розклад:\n"
        f"Дата: {data['date']}\n"
        f"Час: {message.text.strip()} ({config.TIMEZONE})",
        reply_markup=schedule_confirm_keyboard(),
    )


@router.callback_query(F.data == "schedule:confirm")
async def schedule_confirm(callback: CallbackQuery, state: FSMContext, auth: AuthService, bot_manager) -> None:
    await callback.answer()
    if callback.message is None or callback.from_user is None:
        return
    if not await auth.is_admin(callback.from_user.id):
        return
    data = await state.get_data()
    admin = await bot_manager.db.get_user_by_chat_id(str(callback.from_user.id))
    if not admin:
        return
    scheduled_at = datetime.fromisoformat(data["scheduled_at"])
    scheduled_id = await bot_manager.db.create_scheduled_test(
        data["class_id"],
        data["test_id"],
        scheduled_at,
        admin[0],
    )
    await state.clear()
    is_superadmin = await auth.is_superadmin(callback.from_user.id)
    await callback.message.edit_text(
        f"Тест заплановано (ID {scheduled_id}).\n"
        f"Старт: {data['date']} {data['time']} ({config.TIMEZONE})",
        reply_markup=admin_menu_keyboard(is_superadmin),
    )
