from __future__ import annotations

import config


def validate_test_data(data: dict, min_questions: int = 1) -> None:
    test_name = data.get("test_name")
    time_limit = data.get("time_limit")
    questions = data.get("questions")

    if not test_name or time_limit is None or not questions:
        raise ValueError("Missing required test fields")

    if len(questions) < min_questions:
        raise ValueError(f"Test must contain at least {min_questions} questions")

    for raw in questions:
        options = raw.get("options", [])
        answer = raw.get("answer")
        if answer is None or answer < 0 or answer >= len(options):
            raise ValueError(f"Invalid answer for question {raw.get('id')}")
        if len(options) < 2:
            raise ValueError(f"Question {raw.get('id')} needs at least 2 options")


def build_test_preview(data: dict) -> str:
    count = len(data["questions"])
    lines = [
        f"Назва: {data['test_name']}",
        f"Ліміт: {data['time_limit']} сек ({data['time_limit'] // 60} хв)",
        f"Питань: {count}",
    ]
    if count < config.MIN_QUESTIONS:
        lines.append(
            f"⚠️ Рекомендовано ще {config.MIN_QUESTIONS - count} питань "
            f"(мін. {config.MIN_QUESTIONS} для повного тесту)"
        )
    return "\n".join(lines)
