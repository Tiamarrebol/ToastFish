"""SQLite access via Python's sqlite3, matching Model/SqliteControl/Select.cs."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from toastfish.models import (
    ALL_TABLES,
    ENGLISH_TABLES,
    BookCount,
    GlobalConfig,
    GoinWord,
    JpWord,
    Word,
)
from toastfish.sm2 import Card, CardStatus, Parameters


def _cell(row: sqlite3.Row, *names: str, default=""):
    keys = {k.lower(): k for k in row.keys()}
    for name in names:
        key = keys.get(name.lower())
        if key is not None:
            value = row[key]
            if value is None:
                return default
            return value
    return default


def _as_int(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_str(value, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def word_from_row(row: sqlite3.Row) -> Word:
    return Word(
        word_rank=_as_int(_cell(row, "wordRank")),
        status=_as_int(_cell(row, "status")),
        head_word=_as_str(_cell(row, "headWord")),
        us_phone=_as_str(_cell(row, "usphone", "usPhone")),
        uk_phone=_as_str(_cell(row, "ukphone", "ukPhone")),
        us_speech=_as_str(_cell(row, "usspeech", "usSpeech")),
        uk_speech=_as_str(_cell(row, "ukspeech", "ukSpeech")),
        tran_cn=_as_str(_cell(row, "tranCN")),
        pos=_as_str(_cell(row, "pos")),
        tran_other=_as_str(_cell(row, "tranOther")),
        question=_as_str(_cell(row, "question")),
        explain=_as_str(_cell(row, "explain")),
        right_index=_as_str(_cell(row, "rightIndex")),
        exam_type=_as_str(_cell(row, "examType")),
        choice_one=_as_str(_cell(row, "choiceIndexOne")),
        choice_two=_as_str(_cell(row, "choiceIndexTwo")),
        choice_three=_as_str(_cell(row, "choiceIndexThree")),
        choice_four=_as_str(_cell(row, "choiceIndexFour")),
        sentence=_as_str(_cell(row, "sentence")),
        sentence_cn=_as_str(_cell(row, "sentenceCN")),
        phrase=_as_str(_cell(row, "phrase")),
        phrase_cn=_as_str(_cell(row, "phraseCN")),
        difficulty=_as_float(_cell(row, "difficulty"), Parameters.DIFFICULTY_DEFAULT),
        days_between_reviews=_as_float(
            _cell(row, "daysBetweenReviews"), Parameters.DAYS_BETWEEN_REVIEWS_DEFAULT
        ),
        last_score=_as_float(_cell(row, "lastScore")),
        date_last_reviewed=_as_str(_cell(row, "dateLastReviewed")),
    )


def jp_word_from_row(row: sqlite3.Row) -> JpWord:
    return JpWord(
        word_rank=_as_int(_cell(row, "wordRank")),
        book_id=_as_str(_cell(row, "bookID", "bookId")),
        status=_as_int(_cell(row, "status")),
        head_word=_as_str(_cell(row, "headWord")),
        phone=_as_int(_cell(row, "phone", "Phone"), -1),
        tran_cn=_as_str(_cell(row, "tranCN")),
        pos=_as_str(_cell(row, "pos")),
        hiragana=_as_str(_cell(row, "hiragana")),
    )


def goin_word_from_row(row: sqlite3.Row) -> GoinWord:
    return GoinWord(
        word_rank=_as_int(_cell(row, "wordRank")),
        book_id=_as_str(_cell(row, "bookID", "bookId")),
        status=_as_int(_cell(row, "status")),
        romaji=_as_str(_cell(row, "romaji")),
        hiragana=_as_str(_cell(row, "hiragana")),
        katakana=_as_str(_cell(row, "katakana")),
    )


class Store:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.config = GlobalConfig()
        self._ensure_global_columns()
        self.load_global_config()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def list_tables(self) -> List[str]:
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        return [r[0] for r in rows]

    def list_word_banks(self) -> List[Tuple[str, str, int, int]]:
        """Return (table, label, current, total) for each known bank."""
        from toastfish.models import TABLE_LABELS

        counts = {c.book_name: c for c in self.all_counts()}
        out = []
        for table in ALL_TABLES:
            if table not in counts:
                continue
            c = counts[table]
            out.append((table, TABLE_LABELS.get(table, table), c.current, c.number))
        return out

    def _validate_table(self, table: Optional[str] = None) -> str:
        name = table or self.config.book_name
        if name not in ALL_TABLES:
            raise ValueError(f"Unknown word table: {name}")
        return name

    def _ensure_global_columns(self) -> None:
        cols = {
            r[1]
            for r in self.conn.execute("PRAGMA table_info(Global)").fetchall()
        }
        if "EngType" not in cols:
            self.conn.execute(
                "ALTER TABLE Global ADD COLUMN EngType INTEGER NOT NULL DEFAULT 2"
            )
        if "autoLog" not in cols:
            self.conn.execute(
                "ALTER TABLE Global ADD COLUMN autoLog INTEGER NOT NULL DEFAULT 1"
            )
        self.conn.commit()

    def _ensure_sm2_columns(self, table: str) -> None:
        if table not in ENGLISH_TABLES:
            return
        cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if "difficulty" not in cols:
            self.conn.execute(
                f"ALTER TABLE {table} ADD COLUMN difficulty REAL NOT NULL DEFAULT {Parameters.DIFFICULTY_DEFAULT}"
            )
        if "daysBetweenReviews" not in cols:
            self.conn.execute(
                f"ALTER TABLE {table} ADD COLUMN daysBetweenReviews REAL NOT NULL DEFAULT {Parameters.DAYS_BETWEEN_REVIEWS_DEFAULT}"
            )
        if "lastScore" not in cols:
            self.conn.execute(
                f"ALTER TABLE {table} ADD COLUMN lastScore REAL NOT NULL DEFAULT 0"
            )
        if "dateLastReviewed" not in cols:
            self.conn.execute(
                f"ALTER TABLE {table} ADD COLUMN dateLastReviewed TEXT DEFAULT NULL"
            )
        self.conn.commit()

    def load_global_config(self) -> GlobalConfig:
        row = self.conn.execute("SELECT * FROM Global").fetchone()
        if row is None:
            self.config = GlobalConfig()
            return self.config
        self.config = GlobalConfig(
            word_number=_as_int(_cell(row, "currentWordNumber"), 10),
            book_name=_as_str(_cell(row, "currentBookName"), "CET4_1") or "CET4_1",
            auto_play=_as_int(_cell(row, "autoPlay")),
            eng_type=_as_int(_cell(row, "EngType"), 2),
            auto_log=_as_int(_cell(row, "autoLog"), 1),
        )
        if self.config.book_name not in ALL_TABLES:
            self.config.book_name = "CET4_1"
        return self.config

    def update_global_config(self) -> None:
        self.conn.execute(
            "UPDATE Global SET currentWordNumber=?, currentBookName=?, "
            "autoPlay=?, EngType=?, autoLog=?",
            (
                self.config.word_number,
                self.config.book_name,
                self.config.auto_play,
                self.config.eng_type,
                self.config.auto_log,
            ),
        )
        self.conn.commit()

    def update_book_name(self, table: str) -> None:
        table = self._validate_table(table)
        self.config.book_name = table
        self.conn.execute("UPDATE Global SET currentBookName=?", (table,))
        self.conn.commit()

    def update_number(self, number: int) -> None:
        self.config.word_number = int(number)
        self.conn.execute("UPDATE Global SET currentWordNumber=?", (int(number),))
        self.conn.commit()

    def all_counts(self) -> List[BookCount]:
        rows = self.conn.execute("SELECT * FROM Count").fetchall()
        return [
            BookCount(
                book_name=_as_str(_cell(r, "bookName")),
                number=_as_int(_cell(r, "number")),
                current=_as_int(_cell(r, "current")),
            )
            for r in rows
        ]

    def select_count(self, table: Optional[str] = None) -> Tuple[int, int]:
        table = self._validate_table(table)
        row = self.conn.execute(
            "SELECT current, number FROM Count WHERE bookName=?", (table,)
        ).fetchone()
        if row is None:
            return 0, 0
        return int(row[0] or 0), int(row[1] or 0)

    def update_table_count(self, table: Optional[str] = None) -> None:
        table = self._validate_table(table)
        rows = self.conn.execute(f"SELECT status FROM {table}").fetchall()
        count = 0
        for (raw,) in rows:
            try:
                value = int(raw)
            except (TypeError, ValueError):
                value = 0
            if value != 0:
                count += 1
        if table == "Goin":
            count %= 104
        self.conn.execute(
            "UPDATE Count SET current=? WHERE bookName=?", (count, table)
        )
        self.conn.commit()

    def update_count(self, table: Optional[str] = None) -> None:
        table = self._validate_table(table)
        current, _total = self.select_count(table)
        current += 1
        if table == "Goin":
            current %= 104
        self.conn.execute(
            "UPDATE Count SET current=? WHERE bookName=?", (current, table)
        )
        self.conn.commit()

    def update_word_status(self, word_rank: int, table: Optional[str] = None) -> None:
        table = self._validate_table(table)
        self.conn.execute(
            f"UPDATE {table} SET status=1 WHERE wordRank=?", (word_rank,)
        )
        self.conn.commit()

    def reset_table_count(self, table: Optional[str] = None) -> None:
        table = self._validate_table(table)
        self.conn.execute(f"UPDATE {table} SET status=0")
        self.conn.execute("UPDATE Count SET current=0 WHERE bookName=?", (table,))
        self.conn.commit()

    def select_word_list(self, table: Optional[str] = None) -> List[Word]:
        table = self._validate_table(table)
        if table not in ENGLISH_TABLES:
            raise ValueError(f"{table} is not an English word table")
        self._ensure_sm2_columns(table)
        rows = self.conn.execute(f"SELECT * FROM {table}").fetchall()
        return [word_from_row(r) for r in rows]

    def get_random_word_list(self, number: int, table: Optional[str] = None) -> List[Word]:
        import random

        words = [w for w in self.select_word_list(table) if w.status == 0]
        if not words:
            return []
        number = min(number, len(words))
        return random.sample(words, number)

    def get_random_words(self, number: int, pool: Sequence[Word]) -> List[Word]:
        import random

        if number >= len(pool):
            return list(pool)
        return random.sample(list(pool), number)

    def generate_sm2_cards(self, table: Optional[str] = None) -> Tuple[List[Card], List[Card]]:
        new_cards: List[Card] = []
        reviewed: List[Card] = []
        for word in self.select_word_list(table):
            card = Card.from_word(word)
            if card.status != CardStatus.REVIEWED:
                new_cards.append(card)
            else:
                reviewed.append(card)
        return new_cards, reviewed

    def random_new_cards(self, number: int, new_cards: List[Card]) -> List[Card]:
        import random

        pool = list(new_cards)
        number = min(number, len(pool))
        picked = []
        for _ in range(number):
            idx = random.randrange(len(pool))
            picked.append(pool.pop(idx))
        return picked

    def overdue_reviewed_cards(self, max_n: int, reviewed: List[Card]) -> List[Card]:
        pool = sorted(reviewed, key=lambda c: c.percent_overdue, reverse=True)
        return pool[: min(max_n, len(pool))]

    def update_card_database(self, cards: Iterable[Card], table: Optional[str] = None) -> None:
        table = self._validate_table(table)
        for card in cards:
            card.persist_fields()
            self.conn.execute(
                f"UPDATE {table} SET status=?, difficulty=?, daysBetweenReviews=?, "
                f"lastScore=?, dateLastReviewed=? WHERE wordRank=?",
                (
                    int(card.status),
                    card.difficulty,
                    card.days_between_reviews,
                    card.last_score,
                    card.word.date_last_reviewed or None,
                    card.word.word_rank,
                ),
            )
        self.conn.commit()

    def select_jp_word_list(self, table: Optional[str] = None) -> List[JpWord]:
        table = self._validate_table(table)
        rows = self.conn.execute(f"SELECT * FROM {table}").fetchall()
        return [jp_word_from_row(r) for r in rows]

    def get_random_jp_word_list(self, number: int, table: Optional[str] = None) -> List[JpWord]:
        import random

        words = [w for w in self.select_jp_word_list(table) if w.status == 0]
        if not words:
            return []
        number = min(number, len(words))
        return random.sample(words, number)

    def get_random_jp_words(self, number: int, table: Optional[str] = None) -> List[JpWord]:
        import random

        words = self.select_jp_word_list(table)
        number = min(number, len(words))
        return random.sample(words, number)

    def get_goin_word_list(self) -> List[GoinWord]:
        rows = self.conn.execute("SELECT * FROM Goin ORDER BY wordRank").fetchall()
        return [goin_word_from_row(r) for r in rows]

    def get_goin_progress(self) -> int:
        current, _total = self.select_count("Goin")
        return current if current > 0 else 1

    def get_two_goin_random_words(self, current: GoinWord) -> List[GoinWord]:
        import random

        pool = [w for w in self.get_goin_word_list() if w.word_rank != current.word_rank]
        return random.sample(pool, min(2, len(pool)))
