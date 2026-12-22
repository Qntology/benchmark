"""OSWorld v2.1 local public-showcase scenarios (official:false)."""

import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import local_artifacts  # noqa: E402
from benchloop.osworld_v21_local import (  # noqa: E402
    EVIDENCE_ROOT,
    latest_local_summary,
    load_local_scenarios,
    load_showcase,
    read_local_runs,
    run_local_scenarios,
)
from benchloop.results import read_results  # noqa: E402


class OSWorldV21Local(unittest.TestCase):
    def test_showcase_catalog_has_public_task_content(self):
        showcase = load_showcase()
        self.assertGreaterEqual(showcase["task_count"], 1)
        self.assertFalse(showcase["official"])
        for task in showcase["tasks"]:
            self.assertTrue(task["instruction"], task["id"])
            self.assertTrue((task.get("rubric") or {}).get("items"), task["id"])

    def test_all_local_scenarios_are_passed(self):
        document = load_local_scenarios()
        self.assertEqual(document["scenario_count"], 9)
        self.assertFalse(document["official"])
        self.assertEqual(document["scoring_mode"], "internal_scenario")
        ids = {scenario["id"] for scenario in document["scenarios"]}
        self.assertEqual(
            ids,
            {
                "OSW21-000",
                "OSW21-004",
                "OSW21-008",
                "OSW21-024",
                "OSW21-035",
                "OSW21-052",
                "OSW21-053",
                "OSW21-098",
                "OSW21-103",
            },
        )
        for scenario in document["scenarios"]:
            self.assertEqual(scenario["status"], "passed", scenario["id"])
            self.assertEqual(scenario["score"], 1.0, scenario["id"])
            self.assertTrue(scenario["run_id"].startswith("osw21local-"))

    def test_rerun_all_scenarios_passes(self):
        run_id = "test-osw21local"
        shutil.rmtree(EVIDENCE_ROOT / run_id, ignore_errors=True)
        try:
            record = run_local_scenarios(run_id=run_id, write_ledger=False)
            self.assertTrue(record["all_passed"])
            self.assertEqual(record["scenario_count"], 9)
            self.assertEqual(record["passed_count"], 9)
            self.assertFalse(record["official"])
            self.assertIsNone(record["official_score"])
            self.assertTrue(all(row["status"] == "passed" for row in record["scenarios"]))
        finally:
            shutil.rmtree(EVIDENCE_ROOT / run_id, ignore_errors=True)

    def test_local_run_ledger_and_task_results(self):
        runs = read_local_runs()
        self.assertTrue(runs)
        last = runs[-1]
        self.assertTrue(last["all_passed"])
        self.assertEqual(last["passed_count"], 9)
        self.assertFalse(last["official"])
        self.assertIsNone(last["official_score"])
        summary = latest_local_summary()
        self.assertTrue(summary["all_passed"])
        rows = [row for row in read_results() if row.get("suite") == "osworld-v2.1"]
        self.assertTrue(rows)
        self.assertTrue(all(row["status"] == "passed" for row in rows))
        self.assertTrue(all(row["official"] is False for row in rows))
        self.assertTrue(
            all(row["scoring_mode"] == "internal_scenario" for row in rows)
        )
        self.assertTrue(
            all(row["metric"] == "internal_scenario_pass" for row in rows)
        )

    def test_artifact_helpers_round_trip(self):
        workdir = EVIDENCE_ROOT / "_helper_test"
        shutil.rmtree(workdir, ignore_errors=True)
        workdir.mkdir(parents=True, exist_ok=True)
        try:
            pptx = workdir / "deck.pptx"
            local_artifacts.write_pptx(
                pptx,
                [
                    local_artifacts.pptx_slide_xml(
                        "Title",
                        "Body",
                        "Footer",
                        title_style={"font": "Aptos", "size": 2800, "color": "1F4E79", "align": "l"},
                        slide_number="1 / 1",
                    )
                ],
            )
            slide = local_artifacts.read_pptx_slides(pptx)[0]
            self.assertEqual(
                local_artifacts.pptx_shape_style(slide, "Title")["font"], "Aptos"
            )

            xlsx = workdir / "book.xlsx"
            local_artifacts.write_xlsx(xlsx, {"Sheet": [["a", 1], ["b", 2]]})
            self.assertEqual(
                local_artifacts.read_xlsx(xlsx)["Sheet"], [["a", 1], ["b", 2]]
            )

            frames = [bytes([10, 20, 30]) * (8 * 8) for _ in range(3)]
            avi = workdir / "clip.avi"
            local_artifacts.write_avi(avi, frames, 8, 8)
            parsed = local_artifacts.read_avi(avi)
            self.assertEqual(len(parsed["frames"]), 3)
            self.assertEqual(parsed["frames"][0], frames[0])

            triangles = local_artifacts.extrude_polygon(
                [(0, 0), (10, 0), (10, 5), (0, 5)], 4
            )
            stl = workdir / "part.stl"
            local_artifacts.write_binary_stl(stl, triangles)
            stats = local_artifacts.mesh_stats(local_artifacts.read_binary_stl(stl))
            self.assertTrue(stats["watertight"])
            self.assertEqual(stats["components"], 1)
            self.assertAlmostEqual(stats["volume"], 200.0)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()