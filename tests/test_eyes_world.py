import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import eyes_world as world  # noqa: E402

RECORD = {"doc_id": "D1", "data_lang": "ko", "fields": {"sum": 5700000.0, "day": "2026-01-21", "no": "CT-659", "paid": True, "site": "인천", "refs": []}}
GIVEN = {"id": "D1", "facts": {"key_values": {"sum": "5700000", "day": "2026-01-21", "no": "CT-650", "paid": "true"}}}


class EyesWorldTests(unittest.TestCase):
    def setUp(self):
        self.rows = {row.name: row for row in world.asked([RECORD], [GIVEN], {("D1", field): field not in ("no", "site") for field in RECORD["fields"]})}

    def test_the_answers_themselves_are_asked_for_with_what_the_world_knows(self):
        self.assertEqual({name: row.judged for name, row in self.rows.items() if name.startswith("given")},
                         {"given D1 sum": "right", "given D1 day": "right", "given D1 no": "wrong", "given D1 paid": "right", "given D1 site": "missed", "given D1 refs": "right"})

    def test_a_right_answer_is_spoiled_in_every_way_and_a_wrong_one_is_not(self):
        self.assertEqual([self.rows[f"{how} D1 sum"].judged for how in ("dropped", "nearly", "swapped", "made up", "rewritten")], ["missed", "wrong", "wrong", "invented", "right"])
        self.assertEqual((self.rows["rewritten D1 sum"].answer, self.rows["rewritten D1 day"].answer), ("5,700,000.00", "2026년 1월 21일"))
        self.assertEqual([name for name in self.rows if name.endswith(" no")], ["given D1 no"])
        self.assertNotEqual(self.rows["swapped D1 sum"].answer, self.rows["swapped D1 sum"].shown)

    def test_the_pairs_ask_for_both_sides_in_every_language(self):
        rows = world.pairs()
        for lang in "en de es fr ja pt ar cs it ko nl zh".split():
            self.assertGreaterEqual(min(sum(row.group == lang and row.judged == side for row in rows) for side in ("right", "wrong")), 10, lang)
        self.assertEqual(len({row.name for row in rows}), len(rows))
        self.assertFalse([row.name for row in rows if row.judged == "wrong" and row.shown == row.answer])

    def test_nearly_is_one_sign_off(self):
        for seed in range(50):
            for text in ("CT-HB-2026-659", "5700000", "인천 송도"):
                other = world.nearly(text, random.Random(seed))
                self.assertEqual((len(other), sum(a != b for a, b in zip(text, other))), (len(text), 1))


if __name__ == "__main__":
    unittest.main()
