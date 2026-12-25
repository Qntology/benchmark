from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.dataset_review import (
    MIND2WEB2_REPO,  # noqa: E402
    dataset_review_report,
    read_dataset_reviews,
    review_mind2web2,
    review_minecraft,
    review_online_mind2web,
    review_osworld,
)


class TestMind2Web2Review(unittest.TestCase):
    @unittest.skipUnless(MIND2WEB2_REPO.is_dir(), f"the public Mind2Web-2 checkout is not at {MIND2WEB2_REPO} (BENCHLOOP_MIND2WEB2_ROOT)")
    def test_subset_review(self):
        row = review_mind2web2()
        self.assertEqual(row["selected_task_ids"], ["ad_patent", "animation_movies", "llava_commit", "nyc_sport_event"])
        self.assertEqual(row["local_task_count"], 4)
        self.assertEqual(row["check_summary"]["failed"], 0)
        self.assertEqual(row["check_summary"]["skipped"], 0)
        self.assertTrue(row["complexity"]["relative_error"])
        for value in row["complexity"]["relative_error"].values():
            self.assertLessEqual(value, 0.10)
        self.assertFalse(row["official_leaderboard"])
        self.assertIsNone(row["official_score"])


class TestOnlineMind2WebReview(unittest.TestCase):
    def test_label_audit_and_replay(self):
        row = review_online_mind2web()
        self.assertEqual(row["task_count"], 300)
        self.assertEqual(row["labeled_count"], 173)
        self.assertEqual(row["unlabeled_count"], 127)
        self.assertEqual(row["unlabeled_reasons"]["no_public_reference_match_at_threshold"], 78)
        self.assertEqual(row["unlabeled_reasons"]["live_task_update_changed_reference"], 49)
        self.assertEqual(row["manual_audit"]["rejected_count"], 15)
        self.assertEqual(row["manual_audit"]["accepted_count"], 158)
        self.assertEqual(row["manual_audit"]["accepted_distribution"], {"easy": 66, "medium": 80, "hard": 12})
        self.assertEqual(row["local_task_count"], 158)
        reviewed = row["reviewed_replay"]
        self.assertEqual(reviewed["mean_absolute_calibration_delta_pp"], 3.5233)
        self.assertEqual(reviewed["max_absolute_calibration_delta_pp"], 6.0125)
        self.assertEqual(row["check_summary"]["failed"], 0)
        self.assertEqual(row["check_summary"]["skipped"], 0)
        self.assertFalse(row["official_leaderboard"])
        self.assertIsNone(reviewed["local_agent_score"])
        self.assertIsNone(reviewed["official_score"])

    def test_rejected_labels_have_reasons_and_scores(self):
        row = review_online_mind2web()
        rejected = row["manual_audit"]["rejected"]
        self.assertEqual(len({item["task_id"] for item in rejected}), 15)
        for item in rejected:
            self.assertTrue(item["reason"])
            self.assertGreaterEqual(item["match_score"], 0.80)
            self.assertIn(item["difficulty"], ("easy", "medium", "hard"))


class TestOtherSuitesReview(unittest.TestCase):
    def test_osworld_is_aggregate_only(self):
        row = review_osworld()
        self.assertEqual(row["local_task_count"], 0)
        self.assertEqual(row["human_labeled_task_count"], 0)
        self.assertEqual(row["agent_showcase_task_count"], 9)
        self.assertEqual(row["check_summary"]["failed"], 0)
        self.assertEqual(row["verdict"], "aggregate_profile_only_no_local_task_slice")

    def test_minecraft_is_local_sim_baseline_only(self):
        row = review_minecraft()
        self.assertEqual(row["local_task_count"], 0)
        self.assertEqual(row["milestone_steps"], 13)
        self.assertEqual(row["check_summary"]["failed"], 0)
        self.assertEqual(row["verdict"], "local_sim_baseline_no_official_task_slice")

    def test_all_suites_are_unofficial(self):
        report = dataset_review_report()
        self.assertFalse(report["official_leaderboard"])
        self.assertIsNone(report["official_score"])
        self.assertEqual(
            set(report["suites"]),
            {"mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"},
        )
        self.assertEqual(report["summary"]["mind2web2"]["local_task_count"], 4)
        self.assertEqual(report["summary"]["online-mind2web"]["local_task_count"], 158)
        self.assertEqual(report["summary"]["osworld-v2.1"]["local_task_count"], 0)
        self.assertEqual(report["summary"]["minecraft"]["local_task_count"], 0)

    def test_dataset_review_ledger_exists_after_run(self):
        rows = read_dataset_reviews()
        self.assertTrue(rows)
        self.assertFalse(rows[-1]["official_leaderboard"])
        self.assertIsNone(rows[-1]["official_score"])
        self.assertEqual(rows[-1]["schema"], "benchmark_dataset_review_v1")


if __name__ == "__main__":
    unittest.main()
