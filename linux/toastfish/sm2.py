"""SM-2+ scheduling, matching Model/SM2plus/Card.cs and Parameters.cs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import IntEnum
from typing import Optional

from toastfish.models import Word


class Parameters:
    NONE = 0.0
    AGAIN = 0.4
    HARD = 0.6
    GOOD = 0.8
    EASY = 1.0
    CORRECT = 0.7
    DELAY_AGAIN = 1.0
    DELAY_HARD = 5.5
    DELAY_GOOD = 10.0
    DELAY_REVIEW_AGAIN = 10.0
    DELAY_REVIEW_HARD = 15.0
    DELAY_REVIEW_GOOD = 15.0
    DIFFICULTY_DEFAULT = 0.3
    DAYS_BETWEEN_REVIEWS_DEFAULT = 3.0


class CardStatus(IntEnum):
    NEW = 0
    STEP1 = 1
    STEP2 = 2
    RELEARN_STEP1 = 3
    RELEARN_STEP2 = 4
    REVIEWED = 5


@dataclass
class Card:
    word: Word
    difficulty: float = Parameters.DIFFICULTY_DEFAULT
    days_between_reviews: float = Parameters.DAYS_BETWEEN_REVIEWS_DEFAULT
    date_last_reviewed: Optional[datetime] = None
    date_learning_due: Optional[datetime] = None
    last_score: float = 0.0
    status: CardStatus = CardStatus.NEW

    @classmethod
    def from_word(cls, word: Word) -> "Card":
        status = CardStatus(int(word.status or 0))
        last_reviewed = None
        if status == CardStatus.REVIEWED and word.date_last_reviewed:
            try:
                last_reviewed = datetime.fromisoformat(word.date_last_reviewed)
            except ValueError:
                last_reviewed = datetime.now()
        return cls(
            word=word,
            difficulty=word.difficulty if word.difficulty else Parameters.DIFFICULTY_DEFAULT,
            days_between_reviews=(
                word.days_between_reviews
                if word.days_between_reviews
                else Parameters.DAYS_BETWEEN_REVIEWS_DEFAULT
            ),
            last_score=word.last_score or 0.0,
            status=status,
            date_last_reviewed=last_reviewed,
        )

    @property
    def percent_overdue(self) -> float:
        if self.status != CardStatus.REVIEWED or self.date_last_reviewed is None:
            return 0.0
        correct = self.last_score >= Parameters.CORRECT
        days = (datetime.now() - self.date_last_reviewed).total_seconds() / 86400.0
        if correct:
            denom = self.days_between_reviews or 1.0
            return min(2.0, days / denom)
        return 1.0

    def is_due(self) -> bool:
        if self.date_learning_due is None:
            return False
        return datetime.now() >= self.date_learning_due

    def update_card(self, cur_score: float, now: Optional[datetime] = None) -> None:
        """Port of Card.updateCard, including its dateLastReviewed timing."""
        now = now or datetime.now()
        is_lapsed = False
        if self.status in (CardStatus.NEW, CardStatus.STEP1):
            if cur_score == Parameters.EASY:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
                self.last_score = cur_score
            elif cur_score == Parameters.GOOD:
                self.status = CardStatus.STEP2
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_GOOD)
            elif cur_score == Parameters.HARD:
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_HARD)
            elif cur_score == Parameters.AGAIN:
                self.status = CardStatus.STEP1
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_AGAIN)
        elif self.status == CardStatus.STEP2:
            if cur_score == Parameters.EASY:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
                self.last_score = cur_score
            elif cur_score == Parameters.GOOD:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
                self.last_score = cur_score
            elif cur_score == Parameters.HARD:
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_HARD)
            elif cur_score == Parameters.AGAIN:
                self.status = CardStatus.STEP1
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_AGAIN)
        elif self.status == CardStatus.REVIEWED:
            if cur_score == Parameters.AGAIN:
                self.status = CardStatus.RELEARN_STEP1
                is_lapsed = True
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_AGAIN)
                self.last_score = cur_score
        elif self.status == CardStatus.RELEARN_STEP1:
            if cur_score == Parameters.EASY:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
            elif cur_score == Parameters.GOOD:
                self.status = CardStatus.RELEARN_STEP2
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_GOOD)
            elif cur_score == Parameters.HARD:
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_HARD)
            elif cur_score == Parameters.AGAIN:
                self.status = CardStatus.RELEARN_STEP1
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_AGAIN)
        elif self.status == CardStatus.RELEARN_STEP2:
            if cur_score == Parameters.EASY:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
            elif cur_score == Parameters.GOOD:
                self.status = CardStatus.REVIEWED
                self.date_last_reviewed = now
            elif cur_score == Parameters.HARD:
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_HARD)
            elif cur_score == Parameters.AGAIN:
                self.status = CardStatus.RELEARN_STEP1
                self.date_learning_due = now + timedelta(minutes=Parameters.DELAY_REVIEW_AGAIN)

        if self.status != CardStatus.REVIEWED and not is_lapsed:
            return

        # Match C#: dateLastReviewed is set to Now immediately before the span,
        # so daysSpan is ~0 for a card that just became reviewed.
        self.date_last_reviewed = now
        correct = cur_score >= Parameters.CORRECT
        days_span = 0.0
        if correct:
            podue = min(2.0, days_span / (self.days_between_reviews or 1.0))
        else:
            podue = 1.0
        self.difficulty += podue * (8 - 10 * cur_score) / 17
        self.difficulty = min(1.0, max(0.0, self.difficulty))
        dfweight = 3 - 1.7 * self.difficulty
        import random

        if correct:
            self.days_between_reviews *= 1 + (dfweight - 1) * podue * (0.95 + 0.1 * random.random())
        else:
            self.days_between_reviews *= 1 / (1 + 3 * self.difficulty)

    def persist_fields(self) -> None:
        self.word.status = int(self.status)
        self.word.difficulty = self.difficulty
        self.word.days_between_reviews = self.days_between_reviews
        self.word.last_score = self.last_score
        if self.date_last_reviewed is not None:
            self.word.date_last_reviewed = self.date_last_reviewed.isoformat(sep=" ", timespec="seconds")
