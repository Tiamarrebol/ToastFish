import shutil
import tempfile
import unittest
from pathlib import Path

from toastfish.models import CustomizeWord
from toastfish.paths import BUNDLED_DB
from toastfish.session import Session, run_scripted
from toastfish.store import Store


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "inami.db"
        shutil.copy2(BUNDLED_DB, self.db)
        self.store = Store(self.db)
        self.logs = self.tmp / "Log"
        self.session = Session(self.store, logs=self.logs)

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_english_sm2_easy_path(self):
        self.store.update_book_name("CET4_1")
        self.store.config.word_number = 2
        self.store.config.auto_log = 1
        screen = run_scripted(self.session, self.session.start_begin)
        self.assertEqual(screen.kind, "done")
        self.assertTrue(list(self.logs.glob("*_英语.xlsx")))

    def test_english_import_recite_and_quiz(self):
        words = self.store.get_random_word_list(2, "CET4_1")
        screen = run_scripted(self.session, lambda: self.session.start_import(words))
        self.assertEqual(screen.kind, "done")

    def test_japanese_recite_and_quiz(self):
        self.store.update_book_name("StdJp_Mid")
        self.store.config.word_number = 2
        screen = run_scripted(self.session, self.session.start_begin)
        self.assertEqual(screen.kind, "done")

    def test_goin_recite_and_quiz(self):
        self.store.update_book_name("Goin")
        self.store.config.word_number = 2
        screen = run_scripted(self.session, self.session.start_begin)
        self.assertEqual(screen.kind, "done")

    def test_custom(self):
        items = [CustomizeWord("a", "b", "c", "d"), CustomizeWord("e", "f", "g", "h")]
        screen = run_scripted(self.session, lambda: self.session.start_import(items))
        self.assertEqual(screen.kind, "done")
        self.assertIn("背完了", screen.body)

    def test_wrong_then_right_trans_quiz(self):
        words = self.store.get_random_word_list(1, "CET4_1")
        words[0].question = ""
        self.session.start_import(words)
        while self.session.screen.kind == "recitation":
            self.session.handle("1")
        if self.session.screen.kind == "message":
            self.session.handle("ok")
        if self.session.screen.kind == "quiz":
            wrong = "1" if self.session.screen.correct_event != "1" else "2"
            self.session.handle(wrong)
            if self.session.screen.kind == "message":
                self.session.handle("ok")
            screen = run_scripted(self.session, lambda: self.session.screen)
            self.assertEqual(screen.kind, "done")
