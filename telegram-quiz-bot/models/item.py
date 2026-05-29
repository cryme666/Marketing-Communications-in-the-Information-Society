from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class Item:
    id: int
    question: str
    options: list[str]
    answer: int
    image: str | None = None
    audio: str | None = None
    video: str | None = None

    def shuffle_options(self) -> tuple[list[str], int]:
        indexed = list(enumerate(self.options))
        random.shuffle(indexed)
        shuffled_options = [text for _, text in indexed]
        new_answer = next(i for i, (orig, _) in enumerate(indexed) if orig == self.answer)
        return shuffled_options, new_answer

    def with_shuffled_options(self, shuffled_options: list[str], shuffled_answer: int) -> Item:
        return Item(
            id=self.id,
            question=self.question,
            options=shuffled_options,
            answer=shuffled_answer,
            image=self.image,
            audio=self.audio,
            video=self.video,
        )
