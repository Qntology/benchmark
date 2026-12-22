"""Run-event ledger and generated documentation views."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.loop_record import read_run_events, record_execution  # noqa: E402
from benchloop.render_docs import latest_ledger_tip_sha256, render_all  # noqa: E402


class RenderDocs(unittest.TestCase):
    def setUp(self):
        base = ROOT / "ledger" / "evidence"
        base.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix="_test_render_", dir=base))
        (self.root / "suites" / "mind2web2").mkdir(parents=True)
        (self.root / "ledger").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "suites" / "mind2web2" / "manifest.json").write_text(
            json.dumps(
                {
                    "suite": "mind2web2",
                    "order": 1,
                    "status": "test",
                    "official": True,
                    "scoring_mode": "native_official",
                }
            ),
            encoding="utf-8",
        )
        (self.root / "ledger" / "procedure_runs.jsonl").write_text(
            json.dumps(
                {
                    "run_id": "proc-test",
                    "all_local_tracks_passed": True,
                    "suites": [
                        {"suite": "mind2web2", "outcome": "local_subset_target_met"}
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_record_execution_and_render(self):
        event_path = self.root / "ledger" / "run_events.jsonl"
        event = record_execution(
            {
                "suite": "mind2web2",
                "task_id": "ad_patent",
                "run_id": "r1",
                "status": "passed",
                "scoring_tier": "L1_SCHEMA_DET",
            },
            path=event_path,
        )
        self.assertFalse(event["official"])
        self.assertIsNone(event["official_score"])
        self.assertEqual(len(read_run_events(event_path)), 1)

        outputs = render_all(self.root)
        self.assertEqual(len(outputs), 2)
        status = (self.root / "docs" / "generated" / "STATUS_AND_WIP.md").read_text(
            encoding="utf-8"
        )
        summary = (
            self.root / "docs" / "generated" / "LEDGER_RUN_SUMMARY.md"
        ).read_text(encoding="utf-8")
        self.assertIn("mind2web2", status)
        self.assertIn("local_subset_target_met", status)
        self.assertIn("L1_SCHEMA_DET", summary)
        self.assertIn("source_ledger_tip_sha256: GENESIS", status)
        self.assertIn("source_ledger_tip_sha256: GENESIS", summary)

    def test_render_uses_latest_loop_card_hash(self):
        cards = self.root / "ledger" / "loop_cards.jsonl"
        cards.write_text(
            json.dumps({"loop_id": "a", "ledger_hash": "first"})
            + "\n"
            + json.dumps({"loop_id": "b", "ledger_hash": "tip-sha-256"})
            + "\n",
            encoding="utf-8",
        )
        self.assertEqual(latest_ledger_tip_sha256(self.root), "tip-sha-256")
        render_all(self.root)
        for name in ("STATUS_AND_WIP.md", "LEDGER_RUN_SUMMARY.md"):
            text = (self.root / "docs" / "generated" / name).read_text(encoding="utf-8")
            self.assertIn("source_ledger_tip_sha256: tip-sha-256", text)

    def test_run_event_validation(self):
        with self.assertRaises(ValueError):
            record_execution(
                {"suite": "mind2web2", "task_id": "x", "status": "passed"},
                path=self.root / "ledger" / "bad.jsonl",
            )
        with self.assertRaises(ValueError):
            record_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "x",
                    "status": "unknown",
                    "scoring_tier": "L1_SCHEMA_DET",
                },
                path=self.root / "ledger" / "bad.jsonl",
            )


if __name__ == "__main__":
    unittest.main()