import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import ways  # noqa: E402


class WaysTests(unittest.TestCase):
    TWO = {"main": {"a": 0.9, "b": 0.2, "c": 0.5, "d": 0.70}, "whole": {"a": 0.1, "b": 0.8, "c": 0.5, "d": 0.71}}

    def test_the_loss_belongs_to_the_choice_or_to_the_ways(self):
        found = ways.weigh(self.TWO, "main")
        self.assertEqual((found["best_single"], found["wrong"]), ("main", ["b"]), "a way that is nearly as good was no wrong choice")
        self.assertAlmostEqual(found["parent"], 0.61 / 4)
        self.assertAlmostEqual(found["children"], 1 - (0.9 + 0.8 + 0.5 + 0.71) / 4)
        self.assertAlmostEqual(found["parent"] + found["children"], 1 - found["chosen"], msg="nothing is lost between the two")
        self.assertAlmostEqual(ways.weigh(self.TWO, {"a": "main", "b": "whole", "c": "main", "d": "whole"})["parent"], 0)

    def test_a_way_that_left_items_out_is_not_weighed(self):
        with self.assertRaisesRegex(ValueError, "same items"):
            ways.weigh({**self.TWO, "shy": {"a": 1.0}}, "main")
        with self.assertRaisesRegex(ValueError, "nothing to choose"):
            ways.weigh({"main": self.TWO["main"]}, "main")
        with self.assertRaisesRegex(ValueError, "the choice names 'other'"):
            ways.weigh(self.TWO, {"a": "main", "b": "other", "c": "main", "d": "main"})

    def test_the_counter_speaks_like_the_others(self):
        with tempfile.TemporaryDirectory() as folder:
            files = []
            for name, rows in self.TWO.items():
                files.append(f"{name}={folder}/{name}.json")
                Path(folder, f"{name}.json").write_text(__import__("json").dumps(rows), encoding="utf-8")
            run = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/weigh_ways.py"), *files, "--chosen", "main"], capture_output=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("STAGE 조합 고르기: 3 of 4 items", run.stdout)
        self.assertIn("\nFAILS 조합 고르기: b\n", run.stdout)


if __name__ == "__main__":
    unittest.main()
