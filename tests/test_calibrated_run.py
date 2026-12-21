from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.conversation_judge import (  # noqa: E402
    conversation_judge_summary,
    read_judgments,
    score_tree,
)
from benchloop.leaderboard import leaderboard_report  # noqa: E402


RUN_JUDGMENT_IDS = {
    "CJ-20261222-10",
    "CJ-20261222-11",
    "CJ-20261222-12",
    "CJ-20261222-13",
}


def _last_jsonl(path: Path) -> dict:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return json.loads(lines[-1])


class TestCalibratedLocalRun(unittest.TestCase):
    def test_four_task_judgments(self):
        rows = [row for row in read_judgments() if row["judgment_id"] in RUN_JUDGMENT_IDS]
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            {row["task_id"] for row in rows},
            {"ad_patent", "animation_movies", "llava_commit", "nyc_sport_event"},
        )
        for row in rows:
            self.assertEqual(score_tree(row["tree"]), 1.0)
            self.assertEqual(row["suite"], "mind2web2")
        summary = conversation_judge_summary(rows)
        self.assertEqual(summary["partial_completion"], 1.0)
        self.assertEqual(summary["success_rate"], 1.0)
        self.assertEqual(summary["pass3"], 1.0)
        self.assertEqual(summary["tasks"], 4)

    def test_summary_and_run_records_are_local_only(self):
        summary = _last_jsonl(ROOT / "ledger" / "conversation_judge_summary.jsonl")
        self.assertEqual(summary["judgment_ids"], sorted(RUN_JUDGMENT_IDS))
        self.assertFalse(summary["official_leaderboard"])
        self.assertIsNone(summary["official_score"])
        self.assertTrue(all(summary["comparison"].values()))

        run = _last_jsonl(ROOT / "ledger" / "local_benchmark_runs.jsonl")
        self.assertEqual(run["track"], "difficulty_calibrated_local_dev4")
        self.assertTrue(run["target_met_on_local_subset"])
        self.assertEqual(run["state"], "local_subset_target_met_not_official")
        self.assertFalse(run["official_leaderboard"])
        self.assertIsNone(run["official_score"])
        self.assertEqual(run["metrics"], {"partial_completion": 1.0, "success_rate": 1.0, "pass3": 1.0})

    def test_official_leaderboard_is_still_empty(self):
        rows = {row["suite"]: row for row in leaderboard_report()}
        self.assertIsNone(rows["mind2web2"]["our_best"])
        self.assertEqual(rows["mind2web2"]["state"], "no_official_score")
        self.assertIsNone(rows["online-mind2web"]["our_best"])
        self.assertIsNone(rows["osworld-v2.1"]["our_best"])
        self.assertIsNone(rows["minecraft"]["our_best"])

    def test_answers_exist_for_all_four_tasks(self):
        for task_id in ("ad_patent", "animation_movies", "llava_commit", "nyc_sport_event"):
            path = ROOT / "answers" / "deepseek-harness" / task_id / "answer_1.md"
            self.assertTrue(path.is_file(), path)
            self.assertGreater(path.stat().st_size, 500)


if __name__ == "__main__":
    unittest.main()
