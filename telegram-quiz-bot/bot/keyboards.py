from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

FSM_CANCEL_HINT = "\n\n/cancel — скасувати процес"


def fsm_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")],
        ]
    )


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Обрати тест", callback_data="menu:choose_test")],
            [InlineKeyboardButton(text="Мої результати", callback_data="menu:results")],
        ]
    )


def test_list_keyboard(tests: list[tuple[int, str, int]]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=name, callback_data=f"test:{test_id}")]
        for test_id, name, _ in tests
    ]
    rows.append([InlineKeyboardButton(text="На головну", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def scheduled_list_keyboard(scheduled_items) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{item.test_name} ({item.class_name})",
                callback_data=f"scheduled:{item.id}",
            )
        ]
        for item in scheduled_items
    ]
    rows.append([InlineKeyboardButton(text="На головну", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def scheduled_test_keyboard(scheduled_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Почати груповий тест",
                    callback_data=f"scheduled:{scheduled_id}",
                )
            ]
        ]
    )


def answer_keyboard(question_id: int, options: list[str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=option, callback_data=f"answer:{question_id}:{index}")]
        for index, option in enumerate(options)
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def finish_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Пройти знову", callback_data="menu:choose_test")],
            [InlineKeyboardButton(text="Мої результати", callback_data="menu:results")],
        ]
    )


def admin_menu_keyboard(is_superadmin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Створити тест", callback_data="admin:create_test")],
        [InlineKeyboardButton(text="Керування тестами", callback_data="admin:tests")],
        [InlineKeyboardButton(text="Мої класи", callback_data="admin:classes")],
        [InlineKeyboardButton(text="Запланувати тест", callback_data="admin:schedule")],
        [InlineKeyboardButton(text="Аналітика", callback_data="admin:analytics")],
    ]
    if is_superadmin:
        rows.append(
            [InlineKeyboardButton(text="Керування адмінами", callback_data="admin:manage_admins")]
        )
    rows.append([InlineKeyboardButton(text="На головну", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def classes_keyboard(classes) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"{cls.name} ({cls.member_count})", callback_data=f"class:{cls.id}")]
        for cls in classes
    ]
    rows.append([InlineKeyboardButton(text="Створити клас", callback_data="class:create")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def class_detail_keyboard(class_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Додати учня", callback_data=f"class:add:{class_id}")],
            [InlineKeyboardButton(text="Видалити учня", callback_data=f"class:remove:{class_id}")],
            [InlineKeyboardButton(text="Список учнів", callback_data=f"class:list:{class_id}")],
            [InlineKeyboardButton(text="Назад", callback_data="admin:classes")],
        ]
    )


def pick_class_keyboard(classes) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=cls.name, callback_data=f"sched_class:{cls.id}")]
        for cls in classes
    ]
    rows.append([InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pick_test_keyboard(tests) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=name, callback_data=f"sched_test:{test_id}")]
        for test_id, name, _ in tests
    ]
    rows.append([InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wizard_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Зберегти тест", callback_data="wizard:save")],
            [InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")],
        ]
    )


def wizard_question_actions_keyboard(question_count: int) -> InlineKeyboardMarkup:
    rows = []
    if question_count >= 1:
        rows.append([InlineKeyboardButton(text="Зберегти тест", callback_data="wizard:finish")])
    rows.append([InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_manage_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Додати адміна", callback_data="admin:add_admin")],
            [InlineKeyboardButton(text="Зняти адміна", callback_data="admin:remove_admin")],
            [InlineKeyboardButton(text="Список адмінів", callback_data="admin:list_admins")],
            [InlineKeyboardButton(text="Назад", callback_data="admin:menu")],
        ]
    )


def schedule_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Підтвердити", callback_data="schedule:confirm")],
            [InlineKeyboardButton(text="Скасувати", callback_data="fsm:cancel")],
        ]
    )


def admin_tests_list_keyboard(tests: list[tuple[int, str, int]]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=name, callback_data=f"admtest:view:{test_id}")]
        for test_id, name, _ in tests
    ]
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_test_view_keyboard(test_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Переглянути питання", callback_data=f"admtest:questions:{test_id}:0")],
            [InlineKeyboardButton(text="Редагувати", callback_data=f"admtest:edit:{test_id}")],
            [InlineKeyboardButton(text="Назад до списку", callback_data="admin:tests")],
        ]
    )


def admin_test_edit_keyboard(test_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Змінити ліміт часу", callback_data=f"admtest:time:{test_id}")],
            [InlineKeyboardButton(text="Додати питання", callback_data=f"admtest:addq:{test_id}")],
            [InlineKeyboardButton(text="Редагувати питання", callback_data=f"admtest:pickq:{test_id}:0")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admtest:view:{test_id}")],
        ]
    )


def admin_questions_page_keyboard(test_id: int, page: int, total_pages: int) -> InlineKeyboardMarkup:
    rows = []
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀", callback_data=f"admtest:questions:{test_id}:{page - 1}"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="▶", callback_data=f"admtest:questions:{test_id}:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="Редагувати тест", callback_data=f"admtest:edit:{test_id}")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=f"admtest:view:{test_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_pick_question_keyboard(test_id: int, test_data: dict, page: int) -> InlineKeyboardMarkup:
    from bot.services.test_storage import QUESTIONS_PER_PAGE

    questions = test_data.get("questions", [])
    start = page * QUESTIONS_PER_PAGE
    chunk = questions[start : start + QUESTIONS_PER_PAGE]
    rows = [
        [InlineKeyboardButton(text=f"#{q['id']}: {q['question'][:40]}", callback_data=f"admtest:q:{test_id}:{q['id']}")]
        for q in chunk
    ]
    nav = []
    total_pages = max(1, (len(questions) + QUESTIONS_PER_PAGE - 1) // QUESTIONS_PER_PAGE)
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀", callback_data=f"admtest:pickq:{test_id}:{page - 1}"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="▶", callback_data=f"admtest:pickq:{test_id}:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="Назад", callback_data=f"admtest:edit:{test_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_question_edit_keyboard(test_id: int, question_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Змінити текст", callback_data=f"admtest:eqtext:{test_id}:{question_id}")],
            [InlineKeyboardButton(text="Змінити варіанти", callback_data=f"admtest:eqopts:{test_id}:{question_id}")],
            [InlineKeyboardButton(text="Змінити відповідь", callback_data=f"admtest:eqans:{test_id}:{question_id}")],
            [InlineKeyboardButton(text="Видалити питання", callback_data=f"admtest:delq:{test_id}:{question_id}")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admtest:pickq:{test_id}:0")],
        ]
    )

