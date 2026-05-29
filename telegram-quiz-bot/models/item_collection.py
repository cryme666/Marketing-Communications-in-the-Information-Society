from __future__ import annotations

import random
from pathlib import Path

import yaml

import config
from models.item import Item


class ItemCollection:
    def __init__(self, test_name: str, time_limit: int, items: list[Item]) -> None:
        self.test_name = test_name
        self.time_limit = time_limit
        self._items = items

    @property
    def count(self) -> int:
        return len(self._items)

    @classmethod
    def load_yaml(cls, path: str | Path, min_questions: int | None = None) -> ItemCollection:
        path = Path(path)
        minimum = min_questions if min_questions is not None else config.MIN_WIZARD_SAVE_QUESTIONS
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)

        if not isinstance(data, dict):
            raise ValueError(f"Invalid YAML structure in {path}")

        test_name = data.get("test_name")
        time_limit = data.get("time_limit")
        questions = data.get("questions")

        if not test_name or time_limit is None or not questions:
            raise ValueError(f"Missing required fields in {path}")

        if len(questions) < minimum:
            raise ValueError(f"Test must contain at least {minimum} questions: {path}")

        items: list[Item] = []
        for raw in questions:
            options = raw.get("options", [])
            answer = raw.get("answer")
            if answer is None or answer < 0 or answer >= len(options):
                raise ValueError(f"Invalid answer index for question {raw.get('id')} in {path}")

            items.append(
                Item(
                    id=int(raw["id"]),
                    question=str(raw["question"]),
                    options=[str(option) for option in options],
                    answer=int(answer),
                    image=raw.get("image"),
                    audio=raw.get("audio"),
                    video=raw.get("video"),
                )
            )

        return cls(test_name=str(test_name), time_limit=int(time_limit), items=items)

    def shuffle(self) -> None:
        random.shuffle(self._items)

    def get_item(self, index: int) -> Item | None:
        if index < 0 or index >= len(self._items):
            return None
        return self._items[index]

    def all_items(self) -> list[Item]:
        return list(self._items)

    def replace_items(self, items: list[Item]) -> None:
        self._items = items
