import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import pairs  # noqa: E402


class PairsTest(unittest.TestCase):
    def lines(self, seeds, value):
        return pairs.rows("\n".join(json.dumps({"seed": seed, "rifle_s": value(seed)}) for seed in seeds))

    def test_a_gain_on_places_one_has_looked_at_is_no_result(self):
        before, after = self.lines(range(100, 116), lambda s: 60 + s % 5), self.lines(range(100, 116), lambda s: 40 + s % 3)
        fresh = pairs.compare(before, after, "rifle_s", known=[[1, 99, "old"], [116, 200, "old"]])
        self.assertTrue(fresh["result"] and fresh["moved"] < -15 and fresh["down"] == 16)
        self.assertNotIn("NO RESULT", pairs.says(fresh, "rifle_s"))
        seen = pairs.compare(before, after, "rifle_s", known=[[110, 120, "changed on these"]])
        self.assertEqual((seen["result"], seen["looked_at"]), (False, 6))
        self.assertIn("NO RESULT: 6 of these places had been looked at before", pairs.says(seen, "rifle_s"))

    def test_what_never_came_counts_for_the_whole_time(self):
        before, after = self.lines(range(10), lambda s: None if s < 5 else 20), self.lines(range(10), lambda s: 30)
        self.assertEqual(pairs.compare(before, after, "rifle_s", 90)["before"], 55)
        self.assertEqual(pairs.compare(before, after, "rifle_s")["places"], 5, "without it they are left out, and that is seen")
        with self.assertRaisesRegex(ValueError, "only 0 places"):
            pairs.compare(before, self.lines(range(50, 60), lambda s: 1), "rifle_s")


if __name__ == "__main__":
    unittest.main()
