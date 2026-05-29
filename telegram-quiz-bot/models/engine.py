from __future__ import annotations

from datetime import datetime, timezone

from models.item import Item
from models.item_collection import ItemCollection


class Engine:
    def __init__(self) -> None:
        self.collection: ItemCollection | None = None
        self.current_index = 0
        self.answers: dict[int, int] = {}
        self.started_at: datetime | None = None

    def start_test(self, collection: ItemCollection) -> None:
        self.collection = collection
        self.current_index = 0
        self.answers = {}
        self.started_at = datetime.now(timezone.utc)

    def next_question(self) -> Item | None:
        if self.collection is None:
            return None
        return self.collection.get_item(self.current_index)

    def record_answer(self, question_id: int, selected_index: int) -> bool:
        if self.collection is None:
            return False

        item = self.collection.get_item(self.current_index)
        if item is None or item.id != question_id:
            return False

        if question_id in self.answers:
            return item.answer == selected_index

        self.answers[question_id] = selected_index
        is_correct = item.answer == selected_index
        self.current_index += 1
        return is_correct

    def check_answer(self, question_id: int, selected_index: int) -> bool:
        if self.collection is None:
            return False
        for item in self.collection.all_items():
            if item.id == question_id:
                return item.answer == selected_index
        return False

    def is_finished(self) -> bool:
        if self.collection is None:
            return True
        return self.current_index >= self.collection.count

    def get_unanswered_count(self) -> int:
        if self.collection is None:
            return 0
        return self.collection.count - len(self.answers)
