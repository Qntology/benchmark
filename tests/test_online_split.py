"""Online-Mind2Web reviewed local split: site-disjoint and weighted."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class OnlineSplit(unittest.TestCase):
    def test_split_counts_and_site_disjoint(self):
        document = json.loads(
            (ROOT / "suites" / "online-mind2web" / "local_split_v1.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            document["counts"],
            {"dev": 48, "val": 50, "sealed_local_holdout": 60},
        )
        splits = document["splits"]
        sites = document["websites"]
        all_ids = set(splits["dev"]) | set(splits["val"]) | set(splits["sealed_local_holdout"])
        self.assertEqual(len(all_ids), 158)
        self.assertTrue(set(splits["dev"]).isdisjoint(splits["val"]))
        self.assertTrue(set(splits["dev"]).isdisjoint(splits["sealed_local_holdout"]))
        self.assertTrue(set(splits["val"]).isdisjoint(splits["sealed_local_holdout"]))
        self.assertTrue(set(sites["dev"]).isdisjoint(sites["val"]))
        self.assertTrue(set(sites["dev"]).isdisjoint(sites["sealed_local_holdout"]))
        self.assertTrue(set(sites["val"]).isdisjoint(sites["sealed_local_holdout"]))
        self.assertFalse(document["official"])
        self.assertIsNone(document["official_score"])

    def test_weights_match_official_distribution(self):
        document = json.loads(
            (ROOT / "suites" / "online-mind2web" / "local_split_v1.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertAlmostEqual(document["weights"]["easy"], 0.6623, places=3)
        self.assertAlmostEqual(document["weights"]["medium"], 0.9414, places=3)
        self.assertAlmostEqual(document["weights"]["hard"], 3.2478, places=3)


if __name__ == "__main__":
    unittest.main()