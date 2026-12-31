"""Headless recitation / quiz engine matching PushWords / PushJpWords / PushGoinWords."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Union

from toastfish.excel import output_excel
from toastfish.models import CustomizeWord, GoinWord, JpWord, Word
from toastfish.paths import log_dir
from toastfish.sm2 import Card, CardStatus, Parameters
from toastfish.store import Store

ANSWER_LETTERS = {0: "A", 1: "B", 2: "C", 3: "D"}
HotEvent = str  # "1".."4", "S", "ok", "Q"


@dataclass
class Screen:
    kind: str
    title: str = ""
    body: str = ""
    extra: str = ""
    buttons: List[tuple] = field(default_factory=list)
    correct_event: Optional[str] = None
    feedback: Optional[str] = None

    @property
    def idle(self) -> bool:
        return self.kind in ("idle", "done")


IDLE = Screen(kind="idle", title="ToastFish", body="托盘里选择词库后点「开始！」")


class Session:
    def __init__(self, store: Store, logs: Optional[Path] = None):
        self.store = store
        self.logs = Path(logs) if logs else log_dir()
        self.logs.mkdir(parents=True, exist_ok=True)
        self.screen: Screen = IDLE
        self.active = False
        self._handler: Optional[Callable[[HotEvent], None]] = None
        self._after_message: Optional[Callable[[], None]] = None

    def cancel(self) -> None:
        self.active = False
        self._handler = None
        self._after_message = None
        self.screen = IDLE

    def handle(self, event: HotEvent) -> Screen:
        if event == "Q":
            return self.screen
        if self.screen.kind == "done" and event in ("ok", "1"):
            self.cancel()
            return self.screen
        if self.screen.kind == "message" and self._after_message:
            if event in ("ok", "1", "2", "3", "4"):
                nxt = self._after_message
                self._after_message = None
                nxt()
                return self.screen
        if self._handler:
            self._handler(event)
        return self.screen

    def phoneme(self, word: Word) -> str:
        if self.store.config.eng_type == 1:
            return word.us_phone
        return word.uk_phone

    def _message(self, text: str, then: Optional[Callable[[], None]] = None) -> None:
        self._after_message = then
        self.screen = Screen(
            kind="message",
            title="Toast Fish",
            body=text,
            buttons=[("继续", "ok")] if then else [],
        )
        if then is None:
            pass

    def _done(self, text: str = "结束了！恭喜！") -> None:
        self.active = False
        self._handler = None
        self.screen = Screen(kind="done", title="Toast Fish", body=text, buttons=[("好的", "ok")])

    def _log_name(self, suffix: str) -> Path:
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return self.logs / f"{stamp}_{suffix}.xlsx"

    # --- start modes (Begin_Click / random / import) ---

    def start_begin(self) -> Screen:
        self.cancel()
        self.active = True
        table = self.store.config.book_name
        number = self.store.config.word_number
        if table == "Goin":
            self._start_goin_order(number)
        elif table == "StdJp_Mid":
            self._start_jp(number, imported=None)
        else:
            self._start_english_sm2(number)
        return self.screen

    def start_import(self, items: Union[List[Word], List[JpWord], List[CustomizeWord]]) -> Screen:
        self.cancel()
        self.active = True
        if items and isinstance(items[0], Word):
            self.store.update_book_name("GRE_2")
            self._start_english_recite(list(items), imported=True)  # type: ignore[arg-type]
        elif items and isinstance(items[0], JpWord):
            self.store.update_book_name("StdJp_Mid")
            self._start_jp(self.store.config.word_number, imported=list(items))  # type: ignore[arg-type]
        elif items and isinstance(items[0], CustomizeWord):
            self._start_custom(list(items))  # type: ignore[arg-type]
        else:
            self._done("导入文件出错！")
        return self.screen

    def start_random_english(self) -> Screen:
        self.cancel()
        self.active = True
        table = self.store.config.book_name
        if table in ("StdJp_Mid", "Goin"):
            self.store.update_book_name("GRE_2")
        self._start_random_english_quiz(self.store.config.word_number)
        return self.screen

    def start_random_jp(self) -> Screen:
        self.cancel()
        self.active = True
        self.store.update_book_name("StdJp_Mid")
        self._start_random_jp_quiz(self.store.config.word_number)
        return self.screen

    def start_random_goin(self) -> Screen:
        self.cancel()
        self.active = True
        self.store.update_book_name("Goin")
        self._start_random_goin_quiz(self.store.config.word_number)
        return self.screen

    # --- English SM2 ---

    def _start_english_sm2(self, number: int) -> None:
        new_all, reviewed_all = self.store.generate_sm2_cards()
        self._sm2_new = self.store.random_new_cards(number, new_all)
        self._sm2_reviewed = self.store.overdue_reviewed_cards(2 * number, reviewed_all)
        self._sm2_learning: List[Card] = []
        self._sm2_finished: List[Card] = []
        self._sm2_stage = "new"
        self._current_card: Optional[Card] = None
        self._pick_next_sm2()

    def _show_sm2(self, card: Card) -> None:
        word = card.word
        phone = self.phoneme(word)
        sentence = ""
        if word.sentence and len(word.sentence) < 50:
            sentence = f"{word.sentence}\n{word.sentence_cn}"
        elif word.phrase:
            sentence = f"{word.phrase}\n{word.phrase_cn}"
        n_new, n_learn, n_rev = len(self._sm2_new), len(self._sm2_learning), len(self._sm2_reviewed)
        if card.status == CardStatus.REVIEWED:
            head = f"状态：复习  新:{n_new} 背:{n_learn} 复:{n_rev}"
        elif card.status == CardStatus.NEW:
            head = f"状态：新开  新:{n_new} 背:{n_learn} 复:{n_rev}"
        elif card.status in (CardStatus.STEP1, CardStatus.STEP2):
            head = f"状态：新学-阶段{int(card.status)} 新:{n_new} 背:{n_learn} 复:{n_rev}"
        else:
            head = f"状态：重学-阶段{int(card.status) - int(CardStatus.STEP2)} 新:{n_new} 背:{n_learn} 复:{n_rev}"
        self.screen = Screen(
            kind="recitation_sm2",
            title=f"{word.head_word}  ({phone})",
            body=f"{word.pos}. {word.tran_cn}",
            extra=f"{sentence}\n{head}".strip(),
            buttons=[
                ("没有印象", "1"),
                ("记忆模糊", "2"),
                ("暂时记住", "3"),
                ("已经牢记", "4"),
            ],
            correct_event="4",
        )
        self._handler = self._on_sm2_event

    def _on_sm2_event(self, event: HotEvent) -> None:
        score = {
            "1": Parameters.AGAIN,
            "2": Parameters.HARD,
            "3": Parameters.GOOD,
            "4": Parameters.EASY,
        }.get(event)
        if score is None:
            # "S" is voice in Windows; TTS is cut on Linux.
            return
        card = self._current_card
        assert card is not None
        card.update_card(score)
        if card.status == CardStatus.REVIEWED:
            if card in self._sm2_learning:
                self._sm2_learning.remove(card)
            self._sm2_finished.append(card)
        elif card not in self._sm2_learning:
            self._sm2_learning.append(card)
        self._pick_next_sm2()

    def _pick_next_sm2(self) -> None:
        if self._sm2_stage != "remaining":
            self._sm2_learning.sort(key=lambda c: c.date_learning_due or datetime.min)
            for card in list(self._sm2_learning):
                if card.is_due():
                    self._current_card = card
                    self._show_sm2(card)
                    return
        if self._sm2_stage == "new":
            if self._sm2_new:
                self._current_card = self._sm2_new.pop(0)
                self._show_sm2(self._current_card)
                return
            self._sm2_stage = "reviewed"
        if self._sm2_stage == "reviewed":
            if self._sm2_reviewed:
                self._current_card = self._sm2_reviewed.pop(0)
                self._show_sm2(self._current_card)
                return
            self._sm2_stage = "remaining"
        if self._sm2_stage == "remaining":
            if self._sm2_learning:
                self._sm2_learning.sort(key=lambda c: c.date_learning_due or datetime.min)
                self._current_card = self._sm2_learning[0]
                self._show_sm2(self._current_card)
                return
        self._finish_sm2()

    def _finish_sm2(self) -> None:
        self.store.update_card_database(self._sm2_finished)
        finished_words = [c.word for c in self._sm2_finished]
        quiz_words = [c.word for c in self._sm2_finished if c.last_score != Parameters.EASY]
        if self.store.config.auto_log:
            output_excel(self._log_name("英语"), finished_words, "英语")

        def start_quiz():
            if quiz_words:
                all_words = self.store.select_word_list()
                self._start_english_quiz(quiz_words, all_words)
            else:
                self._done()

        if quiz_words:
            self._message("背完了！接下来开始测验记忆模糊的单词！", start_quiz)
        else:
            self._done()

    # --- English recitation (import / non-SM2) ---

    def _start_english_recite(self, words: List[Word], imported: bool) -> None:
        if not imported:
            output_excel(self._log_name("英语"), words, "英语")
        if not words:
            self._done("好..好像词库里没有单词了，您就是摸鱼之王！" if not imported else "结束了！恭喜！")
            return
        self._recite_imported = imported
        self._recite_queue = list(words)
        self._recite_all = list(words)
        self._current_word: Optional[Word] = None
        self._show_english_word()

    def _show_english_word(self) -> None:
        if not self._recite_queue:
            all_words = self.store.select_word_list()

            def go_quiz():
                self._start_english_quiz(self._recite_all, all_words)

            self._message("背完了！接下来开始测验！", go_quiz)
            return
        word = self._recite_queue[0]
        self._current_word = word
        phone = self.phoneme(word)
        sentence = ""
        if word.sentence and len(word.sentence) < 50:
            sentence = f"{word.sentence}\n{word.sentence_cn}"
        elif word.phrase:
            sentence = f"{word.phrase}\n{word.phrase_cn}"
        self.screen = Screen(
            kind="recitation",
            title=f"{word.head_word}  ({phone})",
            body=f"{word.pos}. {word.tran_cn}",
            extra=sentence,
            buttons=[("记住了！", "1"), ("暂时跳过..", "2")],
            correct_event="1",
        )
        self._handler = self._on_english_recite

    def _on_english_recite(self, event: HotEvent) -> None:
        word = self._current_word
        if word is None:
            return
        if event == "1":
            if not self._recite_imported:
                self.store.update_word_status(word.word_rank)
                self.store.update_count()
            if word in self._recite_queue:
                self._recite_queue.remove(word)
            self._show_english_word()
        elif event == "2":
            q = self._recite_queue
            if len(q) == 2:
                q.remove(word)
                q.append(word)
            elif len(q) >= 3:
                q.remove(word)
                q.insert(random.randrange(len(q) - 1) + 1, word)
            self._show_english_word()
        # "3"/S = voice; cut on Linux

    def _start_english_quiz(self, words: List[Word], all_words: List[Word]) -> None:
        trans = [w for w in words if not w.has_fill_question()]
        fill = [w for w in words if w.has_fill_question()]
        self._quiz_all_words = all_words if len(all_words) >= 3 else list(words)
        self._quiz_source = list(words) if len(words) >= 10 else self._quiz_all_words
        self._trans_queue = list(trans)
        self._fill_queue = list(fill)
        self._show_trans_or_fill()

    def _show_trans_or_fill(self) -> None:
        if self._trans_queue:
            self._show_trans_question(self._trans_queue[0], english=True)
            return
        if self._fill_queue:
            self._show_fill_question(self._fill_queue[0])
            return
        self._done()

    def _random_distractors(self, current: Word, pool: Sequence[Word], n: int = 2) -> List[Word]:
        others = [w for w in pool if w.head_word != current.head_word]
        if len(others) < n:
            others = [w for w in self._quiz_all_words if w.head_word != current.head_word]
        return random.sample(others, min(n, len(others)))

    def _show_trans_question(self, current: Word, english: bool = True) -> None:
        distractors = self._random_distractors(current, self._quiz_source, 2)
        options = [current.head_word] + [d.head_word for d in distractors]
        while len(options) < 3:
            options.append("?")
        answer_index = random.randrange(3)
        display = [""] * 3
        display[answer_index] = current.head_word
        fakes = [o for o in options[1:]]
        fi = 0
        for i in range(3):
            if i == answer_index:
                continue
            display[i] = fakes[fi] if fi < len(fakes) else "?"
            fi += 1
        self._quiz_answer = answer_index
        buttons = [(f"{ANSWER_LETTERS[i]}.{display[i]}", str(i + 1)) for i in range(3)]
        self.screen = Screen(
            kind="quiz",
            title="翻译",
            body=current.tran_cn,
            buttons=buttons,
            correct_event=str(answer_index + 1),
        )
        self._current_word = current
        self._handler = self._on_english_trans

    def _on_english_trans(self, event: HotEvent) -> None:
        if event not in ("1", "2", "3", "4"):
            return
        chosen = int(event) - 1
        current = self._current_word
        assert current is not None
        if chosen == self._quiz_answer:
            self._trans_queue.pop(0)
            self._show_trans_or_fill()
            return
        letter = ANSWER_LETTERS.get(self._quiz_answer, "?")
        self._trans_queue.pop(0)
        self._trans_queue.append(current)

        def nxt():
            self._show_trans_or_fill()

        self._message(f"错误 正确答案：{letter}.{current.head_word}", nxt)

    def _show_fill_question(self, current: Word) -> None:
        try:
            answer = int(float(current.right_index)) - 1
        except (TypeError, ValueError):
            answer = 0
        self._quiz_answer = answer
        choices = [
            current.choice_one,
            current.choice_two,
            current.choice_three,
            current.choice_four,
        ]
        buttons = [(c or f"选项{ANSWER_LETTERS[i]}", str(i + 1)) for i, c in enumerate(choices)]
        self.screen = Screen(
            kind="quiz",
            title="选择题",
            body=current.question,
            extra=current.explain,
            buttons=buttons,
            correct_event=str(answer + 1),
        )
        self._current_word = current
        self._handler = self._on_english_fill

    def _on_english_fill(self, event: HotEvent) -> None:
        if event not in ("1", "2", "3", "4"):
            return
        chosen = int(event) - 1
        current = self._current_word
        assert current is not None
        if chosen == self._quiz_answer:
            self._fill_queue.pop(0)
            self._show_trans_or_fill()
            return
        letter = ANSWER_LETTERS.get(self._quiz_answer, "?")
        self._fill_queue.pop(0)
        self._fill_queue.append(current)

        def nxt():
            self._show_trans_or_fill()

        self._message(f"错误, 正确答案：{letter}\n{current.explain}", nxt)

    def _start_random_english_quiz(self, number: int) -> None:
        all_words = self.store.select_word_list()
        test = self.store.get_random_words(number, all_words)
        output_excel(self._log_name("随机英语单词"), test, "英语")
        self._quiz_all_words = all_words
        self._quiz_source = all_words
        self._trans_queue = list(test)
        self._fill_queue = []
        self._show_trans_or_fill()

    # --- Japanese ---

    def _start_jp(self, number: int, imported: Optional[List[JpWord]]) -> None:
        if imported is None:
            words = self.store.get_random_jp_word_list(number, "StdJp_Mid")
            imported_flag = False
            output_excel(self._log_name("日语"), words, "日语")
        else:
            words = list(imported)
            imported_flag = True
        if not words:
            self._done("好..好像词库里没有单词了，您就是摸鱼之王！" if not imported_flag else "结束了！恭喜！")
            return
        self._jp_imported = imported_flag
        self._jp_queue = list(words)
        self._jp_quiz = list(words)
        self._show_jp_word()

    def _show_jp_word(self) -> None:
        if not self._jp_queue:
            def go():
                self._show_jp_quiz()

            self._message("背完了！接下来开始测验！", go)
            return
        word = random.choice(self._jp_queue)
        self._current_jp = word
        line = f"{word.head_word}  ({word.hiragana})"
        if word.phone != -1:
            line += f"  重音：{word.phone}"
        self.screen = Screen(
            kind="recitation",
            title=line,
            body=word.tran_cn,
            extra=word.pos,
            buttons=[("记住了！", "1"), ("暂时跳过..", "2")],
            correct_event="1",
        )
        self._handler = self._on_jp_recite

    def _on_jp_recite(self, event: HotEvent) -> None:
        word = self._current_jp
        if event == "1":
            if not self._jp_imported:
                self.store.update_word_status(word.word_rank, "StdJp_Mid")
                self.store.update_count("StdJp_Mid")
            if word in self._jp_queue:
                self._jp_queue.remove(word)
            self._show_jp_word()
        elif event == "2":
            if word in self._jp_queue:
                self._jp_queue.remove(word)
                self._jp_queue.append(word)
            self._show_jp_word()

    def _show_jp_quiz(self) -> None:
        if not self._jp_quiz:
            self._done()
            return
        current = random.choice(self._jp_quiz)
        self._current_jp = current
        fakes = [w for w in self.store.get_random_jp_words(4, "StdJp_Mid") if w.head_word != current.head_word][:2]
        while len(fakes) < 2:
            fakes.append(JpWord(head_word="?"))
        answer_index = random.randrange(3)
        display = [""] * 3
        display[answer_index] = current.head_word
        fi = 0
        for i in range(3):
            if i == answer_index:
                continue
            display[i] = fakes[fi].head_word
            fi += 1
        self._quiz_answer = answer_index
        self.screen = Screen(
            kind="quiz",
            title="翻译",
            body=current.tran_cn,
            buttons=[(f"{ANSWER_LETTERS[i]}.{display[i]}", str(i + 1)) for i in range(3)],
            correct_event=str(answer_index + 1),
        )
        self._handler = self._on_jp_quiz

    def _on_jp_quiz(self, event: HotEvent) -> None:
        if event not in ("1", "2", "3", "4"):
            return
        chosen = int(event) - 1
        current = self._current_jp
        if chosen == self._quiz_answer:
            if current in self._jp_quiz:
                self._jp_quiz.remove(current)
            self._show_jp_quiz()
            return
        letter = ANSWER_LETTERS.get(self._quiz_answer, "?")

        def nxt():
            self._show_jp_quiz()

        self._message(f"错误 正确答案：{letter}.{current.head_word}", nxt)

    def _start_random_jp_quiz(self, number: int) -> None:
        test = self.store.get_random_jp_words(number, "StdJp_Mid")
        output_excel(self._log_name("随机日语单词"), test, "日语")
        self._jp_quiz = list(test)
        self._show_jp_quiz()

    # --- Goin (no MP3) ---

    def _start_goin_order(self, number: int) -> None:
        goin = self.store.get_goin_word_list()
        progress = self.store.get_goin_progress()
        output_excel(self._log_name("五十音"), goin, "五十音")
        self._goin_all = goin
        self._goin_progress = progress
        self._goin_limit = progress + number
        self._goin_test: List[GoinWord] = []
        self._show_goin_word()

    def _show_goin_word(self) -> None:
        if self._goin_progress >= self._goin_limit:
            def go():
                self._show_goin_quiz()

            self._message("背完了！接下来开始测验！", go)
            return
        idx = (self._goin_progress - 1) % 104
        word = self._goin_all[idx]
        self._current_goin = word
        self.screen = Screen(
            kind="recitation",
            title=f"平假名：{word.hiragana}  片假名：{word.katakana}",
            body=f"罗马音：{word.romaji}",
            extra="Linux 版不播放五十音 MP3。",
            buttons=[("记住了！", "1")],
            correct_event="1",
        )
        self._handler = self._on_goin_recite

    def _on_goin_recite(self, event: HotEvent) -> None:
        if event != "1":
            return
        self._goin_test.append(self._current_goin)
        self.store.update_count("Goin")
        self._goin_progress += 1
        if self._goin_progress > 104:
            self._goin_progress %= 104
            remaining = self._goin_limit - 104
            self._goin_limit = self._goin_progress + max(remaining, 0)
        self._show_goin_word()

    def _start_random_goin_quiz(self, number: int) -> None:
        pool = self.store.get_goin_word_list()
        if len(pool) > number:
            pool = random.sample(pool, number)
        output_excel(self._log_name("随机五十音"), pool, "五十音")
        self._goin_test = list(pool)
        self._show_goin_quiz()

    def _show_goin_quiz(self) -> None:
        if not self._goin_test:
            self._done()
            return
        current = random.choice(self._goin_test)
        self._current_goin = current
        fakes = self.store.get_two_goin_random_words(current)
        qtype = random.randrange(3)
        answer_index = random.randrange(3)
        if qtype == 0:
            title = "选择平假名"
            prompt = current.romaji
            right = current.hiragana
            fake_vals = [f.hiragana for f in fakes]
        elif qtype == 1:
            title = "选择片假名"
            prompt = current.hiragana
            right = current.katakana
            fake_vals = [f.katakana for f in fakes]
        else:
            title = "选择片假名"
            prompt = current.romaji
            right = current.katakana
            fake_vals = [f.katakana for f in fakes]
        display = [""] * 3
        display[answer_index] = right
        fi = 0
        for i in range(3):
            if i == answer_index:
                continue
            display[i] = fake_vals[fi] if fi < len(fake_vals) else "?"
            fi += 1
        self._quiz_answer = answer_index
        self._goin_right_text = right
        self.screen = Screen(
            kind="quiz",
            title=title,
            body=prompt,
            buttons=[(f"{ANSWER_LETTERS[i]}.{display[i]}", str(i + 1)) for i in range(3)],
            correct_event=str(answer_index + 1),
        )
        self._handler = self._on_goin_quiz

    def _on_goin_quiz(self, event: HotEvent) -> None:
        if event not in ("1", "2", "3", "4"):
            return
        chosen = int(event) - 1
        current = self._current_goin
        if chosen == self._quiz_answer:
            if current in self._goin_test:
                self._goin_test.remove(current)
            self._show_goin_quiz()
            return
        letter = ANSWER_LETTERS.get(self._quiz_answer, "?")

        def nxt():
            self._show_goin_quiz()

        self._message(f"错误 正确答案：{letter}.{self._goin_right_text}", nxt)

    # --- custom ---

    def _start_custom(self, words: List[CustomizeWord]) -> None:
        if not words:
            self._done()
            return
        self._custom_queue = list(words)
        self._show_custom()

    def _show_custom(self) -> None:
        if not self._custom_queue:
            self._done("背完了！")
            return
        word = self._custom_queue[0]
        self._current_custom = word
        self.screen = Screen(
            kind="recitation",
            title=word.first_line,
            body=word.second_line,
            extra=f"{word.third_line}\n{word.fourth_line}".strip(),
            buttons=[("记住了！", "1"), ("暂时跳过..", "2")],
            correct_event="1",
        )
        self._handler = self._on_custom

    def _on_custom(self, event: HotEvent) -> None:
        word = self._current_custom
        if event == "1":
            if word in self._custom_queue:
                self._custom_queue.remove(word)
            self._show_custom()
        elif event == "2":
            if word in self._custom_queue:
                self._custom_queue.remove(word)
                self._custom_queue.append(word)
            self._show_custom()


def run_scripted(session: Session, start: Callable[[], Screen], max_steps: int = 20000) -> Screen:
    """Drive a session by always taking the correct / Easy / remembered action."""
    start()
    steps = 0
    while session.screen.kind not in ("done", "idle") and steps < max_steps:
        steps += 1
        screen = session.screen
        if screen.kind == "message":
            session.handle("ok")
        elif screen.correct_event:
            session.handle(screen.correct_event)
        elif screen.kind == "recitation_sm2":
            session.handle("4")
        elif screen.kind == "recitation":
            session.handle("1")
        else:
            session.handle("ok")
    return session.screen
