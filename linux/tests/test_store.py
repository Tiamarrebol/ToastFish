import shutil
import tempfile
import unittest
from pathlib import Path

from toastfish.paths import BUNDLED_DB
from toastfish.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "inami.db"
        shutil.copy2(BUNDLED_DB, self.db)
        self.store = Store(self.db)

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_lists_tables_and_banks(self):
        tables = self.store.list_tables()
        self.assertIn("CET4_1", tables)
        self.assertIn("StdJp_Mid", tables)
        self.assertIn("Goin", tables)
        banks = {row[0]: row for row in self.store.list_word_banks()}
        self.assertIn("CET4_1", banks)
        self.assertEqual(banks["CET4_1"][1], "四级核心词汇")
        self.assertGreater(banks["CET4_1"][3], 0)

    def test_random_unlearned_english(self):
        words = self.store.get_random_word_list(5, "CET4_1")
        self.assertEqual(len(words), 5)
        self.assertTrue(all(w.head_word for w in words))

    def test_progress_update(self):
        word = self.store.get_random_word_list(1, "CET4_1")[0]
        before, total = self.store.select_count("CET4_1")
        self.store.update_word_status(word.word_rank, "CET4_1")
        self.store.update_count("CET4_1")
        after, _ = self.store.select_count("CET4_1")
        self.assertEqual(after, before + 1)
        self.assertGreater(total, after)

    def test_jp_and_goin(self):
        jp = self.store.get_random_jp_word_list(3, "StdJp_Mid")
        self.assertEqual(len(jp), 3)
        goin = self.store.get_goin_word_list()
        self.assertEqual(len(goin), 104)
        self.assertTrue(goin[0].hiragana)
