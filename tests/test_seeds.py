import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import round_card, seeds  # noqa: E402

BANDS = {"seen": [[100, 199, "looked at"], [905, 906, "decided IL-9"]], "judge": [[900, 999, "kept"]]}


class SeedsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        (self.base / "harness").mkdir()
        (self.base / seeds.FILE).write_text(json.dumps(BANDS), encoding="utf-8")

    def test_kept_seeds_are_played_once_and_only_to_decide(self):
        """Of the band that a plan had set aside, twelve matches were played by a study of the same day (2026-12-28)."""
        ask = lambda *what, **more: seeds.ask(self.base, *what, frozen={"lv.battle-R002"}, **more)  # noqa: E731
        self.assertIn("looked at before (looked at)", ask(150, 8))
        self.assertIn("not in the list", ask(300, 8))
        self.assertIn("decide lv.battle-R002", ask(910, 24, judge="lv.battle-R002"))
        for what, more, about in (((890, 11), {}, "kept for a decision"), ((910, 8), {"judge": "lv.battle-R003"}, "is not frozen"), ((300, 8), {"judge": "lv.battle-R002"}, "were not kept"),
                                  ((904, 4), {"judge": "lv.battle-R002"}, "decided IL-9"), ((910, 8), {"judge": "lv.battle-R002", "told": ["people"]}, "told the truth")):
            with self.assertRaisesRegex(ValueError, about):
                ask(*what, **more)

    def test_our_own_bands_do_not_overlap(self):
        bands = seeds.load(ROOT)
        rows = sorted((low, high, kind) for kind, one in bands.items() for low, high, _ in one)
        for (_, high, kind), (low, _, other) in zip(rows, rows[1:]):
            self.assertTrue(high < low or kind == other == "seen", (high, low, kind, other))

    def test_another_level_of_bots_does_not_make_a_seed_new(self):
        used = self.base / "used.jsonl"
        round_card.mark_used("battle-island", ["match 950001 island low realtime"], "IL-9", used)
        self.assertEqual(round_card.used_before("battle-island", ["match 950001 official_like high realtime", "match 950002 island low realtime"], used), {"IL-9": 1})


if __name__ == "__main__":
    unittest.main()
