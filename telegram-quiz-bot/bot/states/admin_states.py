from aiogram.fsm.state import State, StatesGroup


class TestWizardStates(StatesGroup):
    test_name = State()
    time_limit = State()
    question_text = State()
    question_options = State()
    question_answer = State()
    confirm = State()


class ClassStates(StatesGroup):
    create_name = State()
    add_member = State()
    remove_member = State()


class ScheduleStates(StatesGroup):
    pick_class = State()
    pick_test = State()
    pick_date = State()
    pick_time = State()
    confirm = State()


class AdminManageStates(StatesGroup):
    add_admin = State()
    remove_admin = State()


class TestEditStates(StatesGroup):
    edit_time_limit = State()
    add_question_text = State()
    add_question_options = State()
    add_question_answer = State()
    edit_question_text = State()
    edit_question_options = State()
    edit_question_answer = State()
