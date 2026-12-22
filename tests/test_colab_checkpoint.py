"""Resumable Colab run manifests and task ledgers."""

import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.checkpoint import RunStore  # noqa: E402


class ColabCheckpoint(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "ledger" / "evidence" / "_test_colab_checkpoint"
        shutil.rmtree(self.root, ignore_errors=True)
        self.store = RunStore(self.root)
        self.store.create_run(
            run_id="test-run",
            suite="mind2web2",
            track="official_candidate",
            code={"benchmark_commit": "abc", "upstream_commit": "def"},
            dataset={"hf_repo": "osunlp/Mind2Web-2", "revision": "rev"},
            runtime={"provider": "test"},
            agent={"name": "agent", "answers_per_task": 3},
            judge={"mode": "official_api", "model": "judge"},
        )

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_manifest_starts_without_official_score(self):
        manifest = self.store.load_manifest()
        self.assertEqual(manifest["schema"], "colab_benchmark_run_v1")
        self.assertIsNone(manifest["official_score"])
        self.assertFalse(manifest["official_leaderboard"])
        self.assertEqual(manifest["status"], "running")

    def test_task_ledger_and_resume(self):
        self.store.append_task({"task_id": "a", "status": "scored"})
        self.store.append_task({"task_id": "b", "status": "error", "attempt": 1})
        self.store.append_task({"task_id": "c", "status": "running"})
        self.assertEqual(
            self.store.next_shard(["a", "b", "c", "d"], shard_size=10),
            ["b", "c", "d"],
        )
        self.store.append_task({"task_id": "b", "status": "error", "attempt": 2})
        self.assertEqual(
            self.store.next_shard(["a", "b", "c", "d"], shard_size=10, max_attempts=2),
            ["c", "d"],
        )
        token = self.store.write_resume_token(
            ["a", "b", "c", "d"], shard_size=2, max_attempts=2
        )
        self.assertEqual(token["next_task_ids"], ["c", "d"])
        self.assertEqual(token["terminal_count"], 1)
        self.assertEqual(token["remaining_count"], 3)
        self.assertTrue(self.store.resume_path.is_file())

    def test_official_score_requires_scorer_evidence(self):
        with self.assertRaises(ValueError):
            self.store.record_official_score(0.5, evidence_path=self.root / "missing.json")
        evidence = self.root / "scorer" / "official.json"
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps({"score": 0.5}), encoding="utf-8")
        manifest = self.store.record_official_score(0.5, evidence_path=evidence)
        self.assertEqual(manifest["official_score"], 0.5)
        self.assertTrue(manifest["official_leaderboard"])
        self.assertEqual(manifest["status"], "completed")

    def test_atomic_manifest_has_no_tmp_left(self):
        self.store.update_manifest(
            status="paused", official_score=1.0, official_leaderboard=True
        )
        self.assertFalse((self.root / "run_manifest.json.tmp").exists())
        manifest = self.store.load_manifest()
        self.assertEqual(manifest["status"], "paused")
        self.assertIsNone(manifest["official_score"])
        self.assertFalse(manifest["official_leaderboard"])


if __name__ == "__main__":
    unittest.main()