"""Online-Mind2Web local public-reference replay track (official:false)."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.online_local import (  # noqa: E402
    latest_local_summary,
    load_local_scenarios,
    load_reference_trajectories,
    parse_action,
    read_local_runs,
    replay_trajectory,
)
from benchloop.results import read_results  # noqa: E402


class OnlineMind2WebLocal(unittest.TestCase):
    def test_reviewed_scenarios_are_158_and_passed(self):
        document = load_local_scenarios()
        self.assertEqual(document["scenario_count"], 158)
        self.assertFalse(document["official"])
        self.assertEqual(document["scoring_mode"], "internal_scenario")
        self.assertEqual(document["trajectory_mode"], "public_reference_replay")
        self.assertEqual(len(document["scenarios"]), 158)
        for scenario in document["scenarios"]:
            self.assertEqual(scenario["status"], "passed", scenario["task_id"])
            self.assertEqual(scenario["score"], 1.0, scenario["task_id"])
            self.assertTrue(scenario["run_id"].startswith("omwlocal-"))

    def test_rejected_semantic_matches_are_excluded(self):
        audit = json.loads(
            (ROOT / "suites" / "online-mind2web" / "label_audit_v1.json").read_text(
                encoding="utf-8"
            )
        )
        rejected = {row["task_id"] for row in audit["rejected"]}
        scenario_ids = {row["task_id"] for row in load_local_scenarios()["scenarios"]}
        self.assertFalse(rejected & scenario_ids)

    def test_reference_trajectories_are_real_action_sequences(self):
        document = load_reference_trajectories()
        self.assertEqual(document["task_count"], 158)
        self.assertEqual(len(document["trajectories"]), 158)
        for trajectory in document["trajectories"]:
            self.assertEqual(
                len(trajectory["action_reprs"]), trajectory["reference_length"]
            )
            for action_repr in trajectory["action_reprs"]:
                parsed = parse_action(action_repr)
                self.assertIn(
                    parsed["op"], {"CLICK", "TYPE", "SELECT", "HOVER", "ENTER"}
                )

    def test_replay_passes_across_difficulties(self):
        document = load_reference_trajectories()
        by_tier = {}
        for trajectory in document["trajectories"]:
            by_tier.setdefault(trajectory["difficulty"], trajectory)
        self.assertEqual(set(by_tier), {"easy", "medium", "hard"})
        for tier, trajectory in by_tier.items():
            result = replay_trajectory(trajectory)
            self.assertEqual(result["status"], "passed", tier)
            self.assertEqual(result["score"], 1.0, tier)
            self.assertTrue(all(check["ok"] for check in result["checks"]), tier)
            self.assertEqual(
                len(result["steps"]), trajectory["reference_length"], tier
            )

    def test_local_run_ledger_and_task_results(self):
        runs = read_local_runs()
        self.assertTrue(runs)
        last = runs[-1]
        self.assertTrue(last["all_passed"])
        self.assertEqual(last["passed_count"], 158)
        self.assertFalse(last["official"])
        self.assertIsNone(last["official_score"])
        summary = latest_local_summary()
        self.assertTrue(summary["all_passed"])
        rows = [
            row for row in read_results() if row.get("suite") == "online-mind2web"
        ]
        self.assertTrue(rows)
        self.assertTrue(all(row["status"] == "passed" for row in rows))
        self.assertTrue(all(row["official"] is False for row in rows))
        self.assertTrue(
            all(row["scoring_mode"] == "internal_scenario" for row in rows)
        )
        self.assertTrue(
            all(row["metric"] == "local_reference_replay_pass" for row in rows)
        )


if __name__ == "__main__":
    unittest.main()