from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.difficulty import (  # noqa: E402
    agent_partial_difficulty,
    difficulty_report,
    human_time_difficulty,
    mind2web2_complexity_report,
    online_difficulty_catalog,
    online_difficulty_summary,
    online_replay_report,
    osworld_difficulty_report,
    read_difficulty_calibrations,
    reference_length_difficulty,
)


class TestDifficultyDefinitions(unittest.TestCase):
    def test_online_reference_length_thresholds(self):
        self.assertEqual(reference_length_difficulty(1), "easy")
        self.assertEqual(reference_length_difficulty(5), "easy")
        self.assertEqual(reference_length_difficulty(6), "medium")
        self.assertEqual(reference_length_difficulty(10), "medium")
        self.assertEqual(reference_length_difficulty(11), "hard")
        with self.assertRaises(ValueError):
            reference_length_difficulty(0)

    def test_osworld_thresholds(self):
        self.assertEqual(human_time_difficulty(29.9), "easy")
        self.assertEqual(human_time_difficulty(30), "medium")
        self.assertEqual(human_time_difficulty(120), "medium")
        self.assertEqual(human_time_difficulty(120.1), "hard")
        self.assertEqual(agent_partial_difficulty(0.71), "easy")
        self.assertEqual(agent_partial_difficulty(0.7), "medium")
        self.assertEqual(agent_partial_difficulty(0.3), "medium")
        self.assertEqual(agent_partial_difficulty(0.29), "hard")


class TestOnlineMind2WebDifficulty(unittest.TestCase):
    def test_catalog_coverage(self):
        catalog = online_difficulty_catalog()
        self.assertEqual(catalog["task_count"], 300)
        self.assertEqual(catalog["labeled_count"], 173)
        self.assertEqual(catalog["unlabeled_count"], 127)
        self.assertEqual(
            catalog["labeled_distribution"],
            {"easy": 70, "hard": 20, "medium": 83},
        )
        summary = online_difficulty_summary()
        self.assertEqual(summary["official_distribution"], {"easy": 83, "medium": 143, "hard": 74})
        for task in catalog["tasks"]:
            if task["difficulty"] is None:
                self.assertIsNone(task["reference_length"])
                self.assertIn("unavailable_reason", task)
            else:
                self.assertEqual(
                    task["difficulty"],
                    reference_length_difficulty(task["reference_length"]),
                )
                self.assertGreaterEqual(task["reference_source"]["match_score"], 0.8)

    def test_replay_preserves_official_difficulty_mix(self):
        report = online_replay_report()
        self.assertEqual(report["tier_counts"], {"easy": 70, "medium": 83, "hard": 20})
        self.assertEqual(report["official_tier_weights"], {"easy": 83, "medium": 143, "hard": 74})
        self.assertLess(report["mean_absolute_calibration_delta_pp"], 3.0)
        self.assertLess(report["max_absolute_calibration_delta_pp"], 5.0)
        for row in report["agents"]:
            rates = row["tier_success_rate"]
            self.assertGreater(rates["easy"], rates["medium"])
            self.assertGreater(rates["medium"], rates["hard"])
            self.assertLess(abs(row["calibration_delta_pp"]), 5.0)
        self.assertIsNone(report["local_agent_score"])
        self.assertFalse(report["official_leaderboard"])
        self.assertIsNone(report["official_score"])


class TestMind2Web2Difficulty(unittest.TestCase):
    def test_complexity_matched_subset(self):
        report = mind2web2_complexity_report()
        self.assertEqual(report["probe_task_count"], 10)
        self.assertEqual(report["valid_probe_count"], 9)
        self.assertEqual(report["script_errors"][0]["id"], "buy_monitor")
        subset = report["selected_subset"]
        self.assertEqual(
            subset["task_ids"],
            ["ad_patent", "animation_movies", "llava_commit", "nyc_sport_event"],
        )
        self.assertEqual(subset["task_count"], 4)
        self.assertEqual(
            subset["mean_complexity"],
            {"total_nodes": 52.25, "leaf_nodes": 33.5, "depth": 3.75},
        )
        self.assertTrue(report["complexity_matched_within_10pct"])
        self.assertLess(report["all_valid_dev_mean_complexity"]["total_nodes"], 50)
        self.assertIsNone(report["local_agent_score"])


class TestOSWorldAndReport(unittest.TestCase):
    def test_osworld_profile_and_showcase(self):
        report = osworld_difficulty_report()
        self.assertEqual(report["human_difficulty_total"], 108)
        self.assertEqual(report["human_difficulty_distribution"], {"easy": 9, "medium": 61, "hard": 38})
        self.assertEqual(report["time_bin_total"], 108)
        self.assertEqual(report["human_labeled_task_count"], 0)
        self.assertEqual(report["agent_showcase_task_count"], 9)
        self.assertEqual(
            {row["agent_difficulty"] for row in report["agent_showcase"]},
            {"medium", "hard"},
        )
        for row in report["agent_showcase"]:
            self.assertEqual(row["run_count"], 6)
            self.assertEqual(
                row["agent_difficulty"],
                agent_partial_difficulty(row["mean_score"]),
            )

    def test_all_suites_are_unofficial(self):
        report = difficulty_report()
        self.assertFalse(report["official_leaderboard"])
        self.assertIsNone(report["official_score"])
        self.assertEqual(
            set(report["suites"]),
            {"mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"},
        )
        for row in report["suites"].values():
            self.assertFalse(row["official_leaderboard"])
            self.assertIsNone(row["official_score"])
            self.assertIsNone(row["local_agent_score"])

    def test_calibration_ledger(self):
        rows = read_difficulty_calibrations()
        self.assertTrue(rows)
        self.assertEqual(rows[-1]["profile_schema"], "benchmark_difficulty_profile_v1")
        self.assertFalse(rows[-1]["official_leaderboard"])
        self.assertIsNone(rows[-1]["official_score"])


if __name__ == "__main__":
    unittest.main()