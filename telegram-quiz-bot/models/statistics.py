from __future__ import annotations

from models.item_collection import ItemCollection


class Statistics:
    def __init__(self) -> None:
        self.correct_count = 0
        self.total_answered = 0

    def reset(self) -> None:
        self.correct_count = 0
        self.total_answered = 0

    def record_answer(self, question_id: int, is_correct: bool) -> None:
        del question_id
        self.total_answered += 1
        if is_correct:
            self.correct_count += 1

    def calculate_score(self) -> tuple[int, int]:
        return self.correct_count, self.total_answered

    def percentage_correct(self, total_questions: int | None = None) -> float:
        if total_questions is None:
            if self.total_answered == 0:
                return 0.0
            return round((self.correct_count / self.total_answered) * 100, 2)

        if total_questions == 0:
            return 0.0
        return round((self.correct_count / total_questions) * 100, 2)

    def generate_report(self, collection: ItemCollection) -> str:
        correct, answered = self.calculate_score()
        total = collection.count
        percent = self.percentage_correct(total)
        minutes = collection.time_limit // 60

        lines = [
            f"Тест: {collection.test_name}",
            f"Правильних відповідей: {correct} з {total}",
            f"Відповідей дано: {answered}",
            f"Результат: {percent}%",
            f"Ліміт часу тесту: {minutes} хв",
        ]
        return "\n".join(lines)
