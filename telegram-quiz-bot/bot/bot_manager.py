from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from database.db import Database
from models.engine import Engine
from models.item import Item
from models.item_collection import ItemCollection
from models.statistics import Statistics


@dataclass
class QuestionPayload:
    text: str
    question_id: int
    options: list[str]
    question_number: int
    total_questions: int


@dataclass
class UserSession:
    engine: Engine
    statistics: Statistics
    collection: ItemCollection
    shuffled_items: list[Item] = field(default_factory=list)
    user_id: int | None = None
    scheduled_test_id: int | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass
class AnswerResult:
    feedback: str | None
    next_question: QuestionPayload | None
    finished: bool
    is_correct: bool = False
    score_percent: float | None = None


class BotManager:
    WELCOME_TEXT = (
        "Вітаю! Я бот для тестування з маркетингових комунікацій.\n\n"
        "Оберіть тест або перегляньте свої результати."
    )

    def __init__(self, db: Database) -> None:
        self.db = db
        self.sessions: dict[int, UserSession] = {}

    async def start(self, chat_id: int, username: str | None) -> tuple[str, list[tuple[int, str, int]] | None]:
        await self.db.upsert_user(str(chat_id), username)
        if chat_id in self.sessions:
            del self.sessions[chat_id]
        return self.WELCOME_TEXT, None

    async def choose_test(self, chat_id: int) -> tuple[str, list[tuple[int, str, int]], list]:
        user = await self.db.get_user_by_chat_id(str(chat_id))
        scheduled_active = []
        if user:
            scheduled_active = await self.db.fetch_active_scheduled_for_user(user[0])

        if scheduled_active:
            return "У вас є активний груповий тест:", [], scheduled_active

        tests = await self.db.get_all_tests()
        if not tests:
            return "Наразі немає доступних тестів.", [], []
        return "Оберіть тест:", tests, []

    async def begin_test(
        self,
        chat_id: int,
        test_name: str,
        user_id: int | None = None,
        scheduled_test_id: int | None = None,
    ) -> tuple[str, QuestionPayload | None]:
        if scheduled_test_id:
            scheduled = await self.db.get_scheduled_test(scheduled_test_id)
            if not scheduled or scheduled.status != "active":
                return "Груповий тест недоступний або вже завершено.", None
            test_name = scheduled.test_name

        yaml_path = self.db.find_yaml_by_test_name(test_name)
        if yaml_path is None:
            return f"Тест «{test_name}» не знайдено.", None

        collection = ItemCollection.load_yaml(yaml_path)
        collection.shuffle()

        shuffled_items: list[Item] = []
        for item in collection.all_items():
            shuffled_options, shuffled_answer = item.shuffle_options()
            shuffled_items.append(item.with_shuffled_options(shuffled_options, shuffled_answer))

        collection.replace_items(shuffled_items)

        engine = Engine()
        statistics = Statistics()
        engine.start_test(collection)
        statistics.reset()

        if user_id is None:
            user_id = await self.db.upsert_user(str(chat_id), None)

        self.sessions[chat_id] = UserSession(
            engine=engine,
            statistics=statistics,
            collection=collection,
            shuffled_items=shuffled_items,
            user_id=user_id,
            scheduled_test_id=scheduled_test_id,
        )

        minutes = collection.time_limit // 60
        prefix = "Груповий тест" if scheduled_test_id else "Тест"
        intro = (
            f"{prefix} «{collection.test_name}» розпочато.\n"
            f"Питань: {collection.count}. Ліміт часу: {minutes} хв.\n\n"
            "Відповідайте за допомогою кнопок."
        )
        question = self._build_question_payload(chat_id)
        return intro, question

    async def begin_scheduled_test(
        self, chat_id: int, scheduled_test_id: int, user_id: int
    ) -> tuple[str, QuestionPayload | None]:
        scheduled = await self.db.get_scheduled_test(scheduled_test_id)
        if not scheduled:
            return "Запланований тест не знайдено.", None
        if scheduled.status != "active":
            return "Цей груповий тест ще не розпочався або вже завершено.", None

        members = await self.db.get_class_members(scheduled.class_id)
        if not any(int(m.chat_id) == chat_id for m in members):
            return "Ви не є учасником цього класу.", None

        return await self.begin_test(
            chat_id,
            scheduled.test_name,
            user_id,
            scheduled_test_id=scheduled_test_id,
        )

    def send_question(self, chat_id: int) -> QuestionPayload | None:
        return self._build_question_payload(chat_id)

    def _build_question_payload(self, chat_id: int) -> QuestionPayload | None:
        session = self.sessions.get(chat_id)
        if session is None:
            return None

        item = session.engine.next_question()
        if item is None:
            return None

        current_number = session.engine.current_index + 1
        return QuestionPayload(
            text=item.question,
            question_id=item.id,
            options=item.options,
            question_number=current_number,
            total_questions=session.collection.count,
        )

    async def process_answer(
        self, chat_id: int, question_id: int, option_index: int
    ) -> AnswerResult:
        session = self.sessions.get(chat_id)
        if session is None:
            return AnswerResult(
                feedback="Спочатку оберіть тест командою /choose_test.",
                next_question=None,
                finished=False,
            )

        async with session.lock:
            if session.engine.is_finished():
                return AnswerResult(
                    feedback="Тест уже завершено.",
                    next_question=None,
                    finished=False,
                )

            current = session.engine.next_question()
            if current is None or current.id != question_id:
                return AnswerResult(
                    feedback="Це питання вже неактуальне.",
                    next_question=None,
                    finished=False,
                )

            is_correct = session.engine.record_answer(question_id, option_index)
            session.statistics.record_answer(question_id, is_correct)

            if session.engine.is_finished():
                report, score = await self.end_test(chat_id)
                return AnswerResult(
                    feedback=report,
                    next_question=None,
                    finished=True,
                    is_correct=is_correct,
                    score_percent=score,
                )

            next_question = self._build_question_payload(chat_id)
            feedback = "Правильно!" if is_correct else "Неправильно."
            return AnswerResult(
                feedback=feedback,
                next_question=next_question,
                finished=False,
                is_correct=is_correct,
            )

    async def end_test(self, chat_id: int, force: bool = False) -> tuple[str, float | None]:
        session = self.sessions.get(chat_id)
        if session is None:
            return "Немає активного тесту.", None

        report = session.statistics.generate_report(session.collection)
        score = session.statistics.percentage_correct(session.collection.count)
        test_id = await self.db.get_test_id_by_name(session.collection.test_name)
        if test_id and session.user_id:
            await self.db.insert_result(
                session.user_id,
                test_id,
                score,
                scheduled_test_id=session.scheduled_test_id,
            )

        del self.sessions[chat_id]
        suffix = " (автозавершення)" if force else ""
        return f"{report}\n\nТест завершено{suffix}.", score

    async def show_results(self, chat_id: str) -> str:
        results = await self.db.fetch_user_results(str(chat_id))
        if not results:
            return "У вас ще немає збережених результатів."

        lines = ["Ваші результати:"]
        for index, row in enumerate(results, start=1):
            lines.append(
                f"{index}. {row.test_name} — {row.score_percent}% ({row.completed_at})"
            )
        return "\n".join(lines)

    def has_active_session(self, chat_id: int) -> bool:
        return chat_id in self.sessions
