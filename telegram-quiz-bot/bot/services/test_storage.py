from __future__ import annotations

import html
from pathlib import Path

import yaml

import config
from models.item_collection import ItemCollection
from models.test_validator import validate_test_data


QUESTIONS_PER_PAGE = 5


def load_test_data(db, test_name: str) -> dict | None:
    path = db.find_yaml_by_test_name(test_name)
    if path is None:
        return None
    with path.open(encoding="utf-8") as file:
        data = yaml.safe_load(file)
    return data if isinstance(data, dict) else None


async def aload_test_by_id(db, test_id: int) -> dict | None:
    info = await db.get_test_by_id(test_id)
    if not info:
        return None
    test_name, _ = info
    return load_test_data(db, test_name)


def persist_test(db, test_data: dict) -> Path:
    validate_test_data(test_data, min_questions=config.MIN_WIZARD_SAVE_QUESTIONS)
    path = db.save_test_yaml(test_data)
    ItemCollection.load_yaml(path, min_questions=config.MIN_WIZARD_SAVE_QUESTIONS)
    return path


async def async_persist_test(db, test_data: dict) -> Path:
    path = persist_test(db, test_data)
    await db.upsert_test(test_data["test_name"], test_data["time_limit"])
    return path


def _esc(text: str) -> str:
    return html.escape(str(text))


def format_test_overview(test_data: dict) -> str:
    count = len(test_data.get("questions", []))
    lines = [
        f"<b>{_esc(test_data['test_name'])}</b>",
        f"Ліміт: {test_data['time_limit']} сек ({test_data['time_limit'] // 60} хв)",
        f"Питань: {count}",
    ]
    if count < config.MIN_QUESTIONS:
        lines.append(
            f"⚠️ Рекомендовано {config.MIN_QUESTIONS}+ питань (зараз {count})"
        )
    return "\n".join(lines)


def format_question_detail(question: dict) -> str:
    options = question.get("options", [])
    answer = question.get("answer", 0)
    lines = [
        f"<b>Питання {question.get('id')}</b>",
        _esc(question.get("question", "")),
        "",
        "<b>Варіанти:</b>",
    ]
    for index, option in enumerate(options):
        mark = " ✓" if index == answer else ""
        lines.append(f"{index + 1}. {_esc(option)}{mark}")
    return "\n".join(lines)


def format_questions_page(test_data: dict, page: int) -> str:
    questions = test_data.get("questions", [])
    total = len(questions)
    if total == 0:
        return "У тесті ще немає питань."

    pages = max(1, (total + QUESTIONS_PER_PAGE - 1) // QUESTIONS_PER_PAGE)
    page = max(0, min(page, pages - 1))
    start = page * QUESTIONS_PER_PAGE
    chunk = questions[start : start + QUESTIONS_PER_PAGE]

    lines = [f"<b>Питання {start + 1}–{start + len(chunk)} з {total}</b>", ""]
    for q in chunk:
        lines.append(format_question_detail(q))
        lines.append("")
    lines.append(f"Сторінка {page + 1}/{pages}")
    return "\n".join(lines).strip()


def questions_page_count(test_data: dict) -> int:
    total = len(test_data.get("questions", []))
    if total == 0:
        return 1
    return (total + QUESTIONS_PER_PAGE - 1) // QUESTIONS_PER_PAGE


def find_question(test_data: dict, question_id: int) -> dict | None:
    for question in test_data.get("questions", []):
        if int(question.get("id", 0)) == question_id:
            return question
    return None


def renumber_questions(test_data: dict) -> None:
    for index, question in enumerate(test_data.get("questions", []), start=1):
        question["id"] = index


def delete_question(test_data: dict, question_id: int) -> bool:
    questions = test_data.get("questions", [])
    new_questions = [q for q in questions if int(q.get("id", 0)) != question_id]
    if len(new_questions) == len(questions):
        return False
    test_data["questions"] = new_questions
    renumber_questions(test_data)
    return True


def add_question_to_test(test_data: dict, question: dict) -> None:
    questions = test_data.get("questions", [])
    question["id"] = len(questions) + 1
    questions.append(question)
    test_data["questions"] = questions
