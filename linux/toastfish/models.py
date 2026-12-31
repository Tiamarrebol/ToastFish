"""Word-bank records, matching Model/SqliteControl/Select.cs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


ENGLISH_BOOKS = {
    "CET4_1": "四级核心词汇",
    "CET4_3": "四级完整词汇",
    "CET6_1": "六级核心词汇",
    "CET6_3": "六级完整词汇",
    "GMAT_3": "GMAT词汇",
    "GRE_2": "GRE词汇",
    "IELTS_3": "IELTS词汇",
    "TOEFL_2": "TOEFL词汇",
    "SAT_2": "SAT词汇",
    "KaoYan_1": "考研必考词汇",
    "KaoYan_2": "考研完整词汇",
    "Level4_1": "专四真题高频词",
    "Level4luan_2": "专四核心词汇",
    "Level8_1": "专八真题高频词",
    "Level8luan_2": "专八核心词汇",
}

JP_BOOKS = {
    "Goin": "顺序五十音",
    "StdJp_Mid": "标准日本语中级词汇",
}

TABLE_LABELS = {**ENGLISH_BOOKS, **JP_BOOKS}
ENGLISH_TABLES = tuple(ENGLISH_BOOKS.keys())
JP_TABLES = tuple(JP_BOOKS.keys())
ALL_TABLES = ENGLISH_TABLES + JP_TABLES


@dataclass
class Word:
    word_rank: int = 0
    status: int = 0
    head_word: str = ""
    us_phone: str = ""
    uk_phone: str = ""
    us_speech: str = ""
    uk_speech: str = ""
    tran_cn: str = ""
    pos: str = ""
    tran_other: str = ""
    question: str = ""
    explain: str = ""
    right_index: str = ""
    exam_type: str = ""
    choice_one: str = ""
    choice_two: str = ""
    choice_three: str = ""
    choice_four: str = ""
    sentence: str = ""
    sentence_cn: str = ""
    phrase: str = ""
    phrase_cn: str = ""
    difficulty: float = 0.3
    days_between_reviews: float = 3.0
    last_score: float = 0.0
    date_last_reviewed: str = ""

    def has_fill_question(self) -> bool:
        return bool(self.question)


@dataclass
class JpWord:
    word_rank: int = 0
    book_id: str = ""
    status: int = 0
    head_word: str = ""
    phone: int = -1
    tran_cn: str = ""
    pos: str = ""
    hiragana: str = ""


@dataclass
class GoinWord:
    word_rank: int = 0
    book_id: str = ""
    status: int = 0
    romaji: str = ""
    hiragana: str = ""
    katakana: str = ""


@dataclass
class CustomizeWord:
    first_line: str = ""
    second_line: str = ""
    third_line: str = ""
    fourth_line: str = ""


@dataclass
class BookCount:
    book_name: str
    number: int
    current: int


@dataclass
class GlobalConfig:
    word_number: int = 10
    book_name: str = "CET4_1"
    auto_play: int = 0
    eng_type: int = 2
    auto_log: int = 1


@dataclass
class WordType:
    number: int = 10
    word_list: Optional[List[Word]] = None
    jp_word_list: Optional[List[JpWord]] = None
    cust_word_list: Optional[List[CustomizeWord]] = None
