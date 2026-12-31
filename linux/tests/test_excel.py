import shutil
import tempfile
import unittest
from pathlib import Path

from toastfish.excel import import_excel, output_excel
from toastfish.models import CustomizeWord, JpWord, Word
from toastfish.paths import CUSTOM_TEMPLATE


class ExcelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_english_roundtrip(self):
        words = [
            Word(
                head_word="absorb",
                tran_cn="吸收",
                uk_phone="x",
                us_phone="y",
                pos="v",
                question="She was so _______.",
                explain="be absorbed in",
                choice_one="a",
                choice_two="b",
                choice_three="c",
                choice_four="d",
                right_index="2",
            )
        ]
        path = output_excel(self.tmp / "en.xlsx", words, "英语")
        loaded = import_excel(path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].head_word, "absorb")
        self.assertEqual(loaded[0].right_index, "2")

    def test_custom_template(self):
        loaded = import_excel(CUSTOM_TEMPLATE)
        self.assertGreaterEqual(len(loaded), 1)
        self.assertIsInstance(loaded[0], CustomizeWord)
        self.assertTrue(loaded[0].first_line)

    def test_jp_roundtrip(self):
        words = [JpWord(head_word="出会い", tran_cn="相遇", phone=0, hiragana="であい", pos="名词")]
        path = output_excel(self.tmp / "jp.xlsx", words, "日语")
        loaded = import_excel(path)
        self.assertEqual(loaded[0].head_word, "出会い")
        self.assertEqual(loaded[0].phone, 0)
