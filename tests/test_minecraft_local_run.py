from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "ledger" / "minecraft_local_runs.jsonl"
TARGETS = ROOT / "contracts" / "leaderboard_targets_v1.json"
RECHECKS = ROOT / "ledger" / "leaderboard_rechecks.jsonl"


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TestMinecraftLocalRun(unittest.TestCase):
    def test_local_record_is_local_only(self):
        rows = _rows(LEDGER)
        self.assertGreaterEqual(len(rows), 1)
        last = rows[-1]
        self.assertEqual(last["suite"], "minecraft")
        self.assertEqual(last["profile"], "minecraft_like")
        self.assertEqual(last["interface_mode"], "api_assisted")
        self.assertFalse(last["official_leaderboard"])
        self.assertIsNone(last["official_score"])
        self.assertEqual(last["state"], "local_sim_target_met_not_official")
        self.assertTrue(last["target_met_on_local_sim"])
        self.assertEqual(last["metrics"]["milestones_reached"], 13)
        self.assertEqual(last["metrics"]["ladder_len"], 13)
        self.assertEqual(last["metrics"]["supported_rungs"], 13)
        self.assertEqual(last["metrics"]["score_pct"], 100.0)
        self.assertEqual(last["seed_sweep"]["count"], 30)
        self.assertEqual(last["seed_sweep"]["seeds"], list(range(1, 31)))
        self.assertTrue(last["seed_sweep"]["all_reached_13"])
        self.assertEqual(last["seed_sweep"]["unique_state_hashes"], 30)
        self.assertEqual(last["unsupported_rungs"], [])

    def test_corrected_target_is_30_and_not_the_overall_19_17(self):
        mc = json.loads(TARGETS.read_text(encoding="utf-8"))["suites"]["minecraft"]
        self.assertEqual(mc["leader"]["value"], 30.0)
        self.assertEqual(mc["leader"]["name"], "Claude Opus 5.5")
        self.assertEqual(mc["leader"]["tied_with"], ["Claude Opus 5", "GPT-6 Astra"])
        self.assertEqual(mc["snapshot_correction"]["previous_value"], 19.17)
        self.assertEqual(mc["top_by_primary_metric"][0]["value"], 30.0)
        self.assertEqual(mc["top_by_primary_metric"][-1]["value"], 5.0)
        self.assertIn("task=minecraft_nether", mc["leaderboard_url"])

    def test_recheck_correction_record_is_present(self):
        rows = [row for row in _rows(RECHECKS) if row.get("correction")]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertFalse(row["official_leaderboard"])
        self.assertTrue(row["correction"])
        self.assertEqual(row["results"]["minecraft"]["value"], 30.0)
        self.assertEqual(row["results"]["minecraft"]["tied_with"], ["Claude Opus 5", "GPT-6 Astra"])
        self.assertFalse(row["results"]["minecraft"]["matches_snapshot"])

    def test_default_seed_report_is_consistent_with_the_ledger(self):
        report = json.loads((ROOT / "ledger" / "minecraft_like_seed_20261222.json").read_text(encoding="utf-8"))
        self.assertEqual(report["seed"], 20261222)
        self.assertEqual(report["milestones_reached"], 13)
        self.assertEqual(report["supported_rungs"], 13)
        self.assertEqual(report["score_pct"], 100.0)
        self.assertFalse(report["official_leaderboard"])
        self.assertIsNone(report["official_score"])
        reached = [r["id"] for r in report["rungs"] if r["reached"]]
        self.assertEqual(
            reached,
            [
                "log", "crafting_table", "wooden_pickaxe", "cobblestone", "stone_pickaxe", "furnace", "iron_ore", "iron_ingot",
                "kill_hostile_mob", "flint_and_steel", "obsidian", "portal", "enter_nether",
            ],
        )
        for rung in report["rungs"]:
            self.assertTrue(rung["supported"])
            self.assertTrue(rung["reached"])


if __name__ == "__main__":
    unittest.main()
