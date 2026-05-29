"""Smoke tests for core bot logic without Telegram API."""
from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytz

import aiosqlite
import config
from bot.bot_manager import BotManager
from bot.services.giphy import GiphyService
from database.db import Database
from models.engine import Engine
from models.item import Item
from models.item_collection import ItemCollection
from models.test_validator import validate_test_data


def test_yaml_loads() -> None:
    for path in config.TESTS_DIR.glob("*.yaml"):
        collection = ItemCollection.load_yaml(path, min_questions=1)
        label = "OK load" if collection.count >= 20 else "OK load (short)"
        print(f"{label}: {path.name} ({collection.count} questions)")


def test_shuffle_options() -> None:
    item = Item(id=1, question="Q?", options=["A", "B", "C", "D"], answer=2)
    shuffled, new_answer = item.shuffle_options()
    assert len(shuffled) == 4
    assert shuffled[new_answer] == item.options[item.answer]
    print("OK shuffle_options")


def test_engine_flow() -> None:
    yaml_path = next(config.TESTS_DIR.glob("*.yaml"))
    collection = ItemCollection.load_yaml(yaml_path)
    collection.shuffle()
    engine = Engine()
    engine.start_test(collection)
    stats = __import__("models.statistics", fromlist=["Statistics"]).Statistics()

    while not engine.is_finished():
        item = engine.next_question()
        assert item is not None
        is_correct = engine.record_answer(item.id, item.answer)
        stats.record_answer(item.id, is_correct)

    assert stats.percentage_correct(collection.count) == 100.0
    print("OK engine_flow")


def test_giphy_rate_limit() -> None:
    giphy = GiphyService(api_key="test", max_per_user_hour=2, max_global_hour=3)
    chat_id = 42
    assert giphy.can_send(chat_id)
    giphy.record_send(chat_id)
    giphy.record_send(chat_id)
    assert not giphy.can_send(chat_id)
    assert giphy.should_send_on_correct(chat_id) is False
    for _ in range(3):
        assert giphy.should_send_on_correct(chat_id) is False
    assert giphy.should_send_on_correct(chat_id) is True
    print("OK giphy_rate_limit")


def test_validate_wizard_data() -> None:
    data = {
        "test_name": "Test validation",
        "time_limit": 900,
        "questions": [
            {
                "id": 1,
                "question": "Question 1?",
                "options": ["A", "B", "C", "D"],
                "answer": 0,
            }
        ],
    }
    validate_test_data(data, min_questions=1)
    print("OK validate_wizard_data_min_one")

    data_full = {
        **data,
        "questions": [
            {
                "id": i + 1,
                "question": f"Question {i + 1}?",
                "options": ["A", "B", "C", "D"],
                "answer": 0,
            }
            for i in range(20)
        ],
    }
    validate_test_data(data_full, min_questions=20)
    print("OK validate_wizard_data_full")


async def test_database_roles_and_schedule() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        db = Database(db_path)
        await db.init_db()
        await db.sync_tests_from_yaml(config.TESTS_DIR)

        await db.sync_superadmins(["111"])
        role = await db.get_user_role("111", ["111"])
        assert role == "superadmin"

        student_id = await db.upsert_user("222", "student1")
        admin_id = await db.upsert_user("111", "superadmin")
        await db.grant_admin("student1", admin_id)
        role = await db.get_user_role("222", ["111"])
        assert role == "admin"

        class_id = await db.create_class("Group A", admin_id)
        assert class_id is not None
        await db.add_class_member(class_id, student_id, admin_id)

        tests = await db.get_all_tests()
        scheduled_at = datetime.now(pytz.UTC) - timedelta(minutes=1)
        sched_id = await db.create_scheduled_test(
            class_id, tests[0][0], scheduled_at, admin_id
        )
        due = await db.fetch_due_scheduled_tests()
        assert any(item.id == sched_id for item in due)

        await db.activate_scheduled_test(sched_id)
        scheduled = await db.get_scheduled_test(sched_id)
        assert scheduled is not None
        assert scheduled.status == "active"

        active = await db.fetch_active_scheduled_for_user(student_id)
        assert len(active) == 1

        manager = BotManager(db)
        intro, question = await manager.begin_scheduled_test(222, sched_id, student_id)
        assert question is not None
        assert "Груповий" in intro

        while question is not None:
            payload = manager.send_question(222)
            assert payload is not None
            result = await manager.process_answer(222, payload.question_id, 0)
            if result.finished:
                break
            question = result.next_question

        results = await db.fetch_user_results("222")
        assert len(results) == 1
        print("OK database_roles_and_schedule")


async def test_scheduled_test_expiry() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        db = Database(db_path)
        await db.init_db()
        await db.sync_tests_from_yaml(config.TESTS_DIR)

        admin_id = await db.upsert_user("111", "admin")
        student_id = await db.upsert_user("222", "student1")
        class_id = await db.create_class("Group A", admin_id)
        await db.add_class_member(class_id, student_id, admin_id)

        tests = await db.get_all_tests()
        test_id = tests[0][0]

        scheduled_at = datetime.now(pytz.UTC) - timedelta(minutes=1)
        sched_id = await db.create_scheduled_test(class_id, test_id, scheduled_at, admin_id)
        await db.activate_scheduled_test(sched_id)

        async with aiosqlite.connect(db_path) as conn:
            past_started = (datetime.now(pytz.UTC) - timedelta(hours=2)).replace(microsecond=0).isoformat()
            await conn.execute(
                "UPDATE scheduled_tests SET started_at = ? WHERE id = ?",
                (past_started, sched_id),
            )
            await conn.commit()

        expired = await db.fetch_expired_active_scheduled()
        assert any(item.id == sched_id for item in expired), expired

        manager = BotManager(db)
        intro, question = await manager.begin_scheduled_test(222, sched_id, student_id)
        assert question is not None

        from bot.services.scheduler import complete_expired_sessions
        from unittest.mock import AsyncMock

        bot = AsyncMock()
        await complete_expired_sessions(bot, db, manager)
        assert not manager.has_active_session(222)

        scheduled = await db.get_scheduled_test(sched_id)
        assert scheduled is not None
        assert scheduled.status == "completed"

        results = await db.fetch_user_results("222")
        assert len(results) == 1

        admin_notified = any(
            call.args[0] == 111 and "Груповий тест завершено" in call.args[1]
            for call in bot.send_message.call_args_list
        )
        assert admin_notified
        print("OK scheduled_test_expiry")


async def test_admin_notification_on_early_completion() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        db = Database(db_path)
        await db.init_db()
        await db.sync_tests_from_yaml(config.TESTS_DIR)

        admin_id = await db.upsert_user("111", "teacher")
        student_id = await db.upsert_user("222", "student1")
        class_id = await db.create_class("Group B", admin_id)
        await db.add_class_member(class_id, student_id, admin_id)

        tests = await db.get_all_tests()
        sched_id = await db.create_scheduled_test(
            class_id,
            tests[0][0],
            datetime.now(pytz.UTC) + timedelta(hours=1),
            admin_id,
        )
        await db.activate_scheduled_test(sched_id)

        manager = BotManager(db)
        intro, question = await manager.begin_scheduled_test(222, sched_id, student_id)
        assert question is not None

        while question is not None:
            payload = manager.send_question(222)
            assert payload is not None
            result = await manager.process_answer(222, payload.question_id, 0)
            if result.finished:
                break
            question = result.next_question

        from bot.services.scheduler import complete_early_finished_tests
        from unittest.mock import AsyncMock

        bot = AsyncMock()
        await complete_early_finished_tests(bot, db)

        scheduled = await db.get_scheduled_test(sched_id)
        assert scheduled is not None
        assert scheduled.status == "completed"

        admin_notified = any(
            call.args[0] == 111 and "Не здали" not in call.args[1]
            for call in bot.send_message.call_args_list
        )
        assert admin_notified
        print("OK admin_notification_on_early_completion")


async def test_database_and_bot_manager() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        db = Database(db_path)
        await db.init_db()
        await db.sync_tests_from_yaml(config.TESTS_DIR)

        tests = await db.get_all_tests()
        assert len(tests) >= 2

        user_id = await db.upsert_user("111", "tester")
        manager = BotManager(db)
        await manager.start(111, "tester")

        test_name = tests[0][1]
        intro, question = await manager.begin_test(111, test_name, user_id)
        assert "розпочато" in intro.lower()
        assert question is not None

        while question is not None:
            payload = manager.send_question(111)
            assert payload is not None
            result = await manager.process_answer(111, payload.question_id, 0)
            if result.finished:
                break
            question = result.next_question

        results = await db.fetch_user_results("111")
        assert len(results) == 1
        print("OK database_and_bot_manager")


def main() -> None:
    test_yaml_loads()
    test_shuffle_options()
    test_engine_flow()
    test_giphy_rate_limit()
    test_validate_wizard_data()
    asyncio.run(test_database_and_bot_manager())
    asyncio.run(test_database_roles_and_schedule())
    asyncio.run(test_scheduled_test_expiry())
    asyncio.run(test_admin_notification_on_early_completion())
    print("All smoke tests passed.")


if __name__ == "__main__":
    main()
