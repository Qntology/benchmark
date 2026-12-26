"""Resumable Colab run manifests and task ledgers."""

import hashlib
import json
import os
import shutil
import sys
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.checkpoint import (  # noqa: E402
    RunStore,
    atomic_write_json,
    package_submission_zip,
    package_verified_submission,
    promote_checkpoint,
    promote_run_checkpoint,
)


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

    def test_atomic_write_json_fsyncs_before_replace(self):
        path = self.root / "durable.json"
        events = []
        original_fsync = os.fsync
        original_replace = os.replace

        def fake_fsync(fd):
            events.append("fsync")
            return original_fsync(fd)

        def fake_replace(src, dst):
            events.append(("replace", str(src), str(dst)))
            return original_replace(src, dst)

        with mock.patch("benchloop.colab.checkpoint.os.fsync", side_effect=fake_fsync), mock.patch(
            "benchloop.colab.checkpoint.os.replace", side_effect=fake_replace
        ):
            atomic_write_json(path, {"ok": True})
        self.assertTrue(path.is_file())
        self.assertIn("fsync", events)
        replace_index = next(i for i, event in enumerate(events) if isinstance(event, tuple))
        self.assertLess(events.index("fsync"), replace_index)
        replace_event = events[replace_index]
        self.assertTrue(replace_event[1].endswith(".tmp"))
        self.assertEqual(replace_event[2], str(path))

    def test_a_file_that_is_being_read_is_replaced_a_moment_later(self):
        """Windows refuses to replace a file while a virus scanner reads it. The whole test run was red for that once, and green a minute later."""
        path, put, refused = self.root / "busy.json", os.replace, [PermissionError(5, "busy")] * 2
        path.parent.mkdir(parents=True, exist_ok=True)

        def replace(source, destination):
            if refused:
                raise refused.pop()
            put(source, destination)

        with mock.patch("benchloop.colab.checkpoint.os.replace", side_effect=replace):
            atomic_write_json(path, {"ok": True})
        self.assertEqual((json.loads(path.read_text(encoding="utf-8")), refused), ({"ok": True}, []))

    def test_promote_checkpoint_uses_part_fsync_and_os_replace(self):
        work_root = self.root / "work"
        drive_root = self.root / "drive"
        source = work_root / "run-promote"
        (source / "logs").mkdir(parents=True)
        (source / "run_manifest.json").write_text('{"run_id": "run-promote"}\n', encoding="utf-8")
        (source / "logs" / "worker.log").write_text("line\n", encoding="utf-8")
        events = []
        original_fsync = os.fsync
        original_replace = os.replace

        def fake_fsync(fd):
            events.append(("fsync", None, None))
            return original_fsync(fd)

        def fake_replace(src, dst):
            events.append(("replace", str(src), str(dst), Path(src).exists()))
            return original_replace(src, dst)

        with mock.patch("benchloop.colab.checkpoint.os.fsync", side_effect=fake_fsync), mock.patch(
            "benchloop.colab.checkpoint.os.replace", side_effect=fake_replace
        ):
            result = promote_run_checkpoint(work_root, drive_root, "run-promote")
        destination = drive_root / "run-promote"
        part = drive_root / "run-promote.part"
        self.assertTrue(result["promoted"])
        self.assertTrue(result["fsynced"])
        self.assertEqual(result["run_id"], "run-promote")
        self.assertGreaterEqual(result["files"], 2)
        self.assertTrue((destination / "run_manifest.json").is_file())
        self.assertTrue((destination / "logs" / "worker.log").is_file())
        self.assertFalse(part.exists())
        self.assertTrue(any(event[0] == "fsync" for event in events))
        replace_events = [event for event in events if event[0] == "replace"]
        self.assertTrue(replace_events)
        self.assertEqual(replace_events[-1][1], str(part))
        self.assertEqual(replace_events[-1][2], str(destination))
        self.assertTrue(replace_events[-1][3])
        first_fsync = next(i for i, event in enumerate(events) if event[0] == "fsync")
        last_replace = max(i for i, event in enumerate(events) if event[0] == "replace")
        self.assertLess(first_fsync, last_replace)

    def test_promote_checkpoint_replaces_existing_destination(self):
        source = self.root / "work2" / "run-existing"
        source.mkdir(parents=True)
        (source / "run_manifest.json").write_text('{"v": 2}\n', encoding="utf-8")
        destination = self.root / "drive2" / "run-existing"
        destination.mkdir(parents=True)
        (destination / "old.txt").write_text("old", encoding="utf-8")
        result = promote_checkpoint(source, destination)
        self.assertTrue(result["promoted"])
        self.assertTrue((destination / "run_manifest.json").is_file())
        self.assertFalse((destination / "old.txt").exists())
        self.assertFalse((self.root / "drive2" / "run-existing.part").exists())
        self.assertFalse((self.root / "drive2" / "run-existing.prev").exists())

    def _valid_online_result(self, task_id: str) -> dict:
        return {
            "schema_version": "online-mind2web-v2",
            "task": "Find the example page.",
            "task_id": task_id,
            "agent_final_answer": "Done.",
            "reference_length": 7,
            "action_history": [
                {
                    "step": 0,
                    "screenshot": "0000.png",
                    "url": "https://example.com/",
                    "action": "page -> NAVIGATE -> initial navigation | SUCCESS",
                    "action_status": "SUCCESS",
                    "thought": "Navigate.",
                },
                {
                    "step": 1,
                    "screenshot": "0001.png",
                    "url": "https://example.com/result",
                    "action": "TASK_COMPLETE -> ANSWER: Done.",
                    "action_status": None,
                    "thought": None,
                },
            ],
        }

    def _task_folder(self, parent: Path, task_id: str) -> Path:
        folder = parent / task_id
        trajectory = folder / "trajectory"
        trajectory.mkdir(parents=True, exist_ok=True)
        (folder / "result.json").write_text(
            json.dumps(self._valid_online_result(task_id)), encoding="utf-8"
        )
        (trajectory / "0000.png").write_bytes(b"png0")
        (trajectory / "0001.png").write_bytes(b"png1")
        return folder

    def test_package_submission_zip_for_verified_task_folders(self):
        folder = self._task_folder(self.root / "submission-src", "abc123def456")
        output = self.root / "submission.zip"
        result = package_submission_zip([folder], output)
        self.assertTrue(result["packaged"])
        self.assertTrue(result["verified"])
        self.assertEqual(result["task_ids"], ["abc123def456"])
        self.assertEqual(result["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
        self.assertFalse((self.root / "submission.zip.part").exists())
        with zipfile.ZipFile(output) as archive:
            names = archive.namelist()
        self.assertEqual(
            names,
            [
                "abc123def456/result.json",
                "abc123def456/trajectory/0000.png",
                "abc123def456/trajectory/0001.png",
            ],
        )

    def test_package_submission_zip_rejects_invalid_task_folder(self):
        folder = self._task_folder(self.root / "submission-bad", "bad123")
        document = self._valid_online_result("bad123")
        document["action_history"][0].pop("thought")
        (folder / "result.json").write_text(json.dumps(document), encoding="utf-8")
        output = self.root / "bad-submission.zip"
        with self.assertRaises(ValueError):
            package_submission_zip([folder], output)
        self.assertFalse(output.exists())
        self.assertFalse((self.root / "bad-submission.zip.part").exists())

    def test_package_verified_submission_from_run_trajectories(self):
        run_dir = self.root / "run-package"
        trajectories = run_dir / "trajectories"
        folder = self._task_folder(trajectories, "abc123def456")
        self.assertTrue((folder / "result.json").is_file())
        result = package_verified_submission(run_dir)
        self.assertTrue(result["packaged"])
        self.assertTrue((run_dir / "submission.zip").is_file())
        self.assertEqual(result["task_ids"], ["abc123def456"])


if __name__ == "__main__":
    unittest.main()