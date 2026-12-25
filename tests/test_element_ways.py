import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import element_ways  # noqa: E402


class ElementWaysTests(unittest.TestCase):
    def test_every_way_puts_the_same_candidates_in_its_own_order(self):
        # right, rank, official score, meaning, words, place in the mixed order
        found = {"rows": [[False, 0, .9, .8, 0.0, 1], [True, 1, .8, .7, 3.0, 0], [False, 2, .7, .7, 1.0, 2]]}
        self.assertEqual({way: element_ways.place(found["rows"], way) for way in element_ways.WAYS}, {"words": 0, "meaning": 2, "both": 0}, "a tie counts against the way")
        missing, silent = {"rows": [[False, 0, .9, .8, 0.0, 0]]}, {"rows": [[False, 0, .9, None, 0.0, None], [True, 1, .8, None, 0.0, None]]}
        features = {"a": found, "b": missing, "c": silent}
        self.assertEqual(element_ways.scores(features, "words"), {"action 0000": 1.0, "action 0001": 0.0, "action 0002": 0.5})
        self.assertEqual(element_ways.scores(features, "both"), {"action 0000": 1.0, "action 0001": 0.0, "action 0002": 0.0})
        legs = element_ways.by_leg(features)
        self.assertEqual({leg: sum(checks.values()) for leg, checks in legs.items()}, {"후보 모으기": 2, "허브 누르기": 2, "순위 합치기": 1})


if __name__ == "__main__":
    unittest.main()
