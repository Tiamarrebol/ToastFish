import unittest

from toastfish.models import Word
from toastfish.sm2 import Card, CardStatus, Parameters


class Sm2Tests(unittest.TestCase):
    def test_easy_graduates_new_card(self):
        card = Card.from_word(Word(head_word="test", status=0))
        self.assertEqual(card.status, CardStatus.NEW)
        card.update_card(Parameters.EASY)
        self.assertEqual(card.status, CardStatus.REVIEWED)
        self.assertEqual(card.last_score, Parameters.EASY)

    def test_good_keeps_learning(self):
        card = Card.from_word(Word(head_word="test", status=0))
        card.update_card(Parameters.GOOD)
        self.assertEqual(card.status, CardStatus.STEP2)
        self.assertIsNotNone(card.date_learning_due)
        self.assertFalse(card.is_due())

    def test_again_on_reviewed_relearns(self):
        word = Word(head_word="test", status=int(CardStatus.REVIEWED), last_score=1.0)
        word.date_last_reviewed = "2020-01-01 00:00:00"
        card = Card.from_word(word)
        self.assertEqual(card.status, CardStatus.REVIEWED)
        card.update_card(Parameters.AGAIN)
        self.assertEqual(card.status, CardStatus.RELEARN_STEP1)
