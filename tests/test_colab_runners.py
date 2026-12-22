"""Colab bootstrap and official-scorer shard planning (no network calls)."""

import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.bootstrap import bootstrap, plan_bootstrap, suite_pin  # noqa: E402
from benchloop.colab.checkpoint import RunStore  # noqa: E402
from benchloop.colab.runners import (  # noqa: E402
    artifact_status,
    load_task_ids,
    plan_scorer_shard,
    run_scorer_shard,
    task_ids_for_suite,
)


class ColabRunners(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "ledger" / "evidence" / "_test_colab_runners"
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_suite_pins_and_exclusions(self):
        self.assertEqual(
            suite_pin("mind2web2")["commit"],
            "1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee",
        )
        self.assertEqual(
            suite_pin("online-mind2web")["commit"],
            "1a8db93168d5d7870402b7f453160e1c557153c8",
        )
        with self.assertRaises(ValueError):
            suite_pin("osworld-v2.1")
        with self.assertRaises(ValueError):
            suite_pin("minecraft")

    def test_task_id_loading(self):
        self.assertEqual(len(task_ids_for_suite("mind2web2")), 10)
        self.assertEqual(len(task_ids_for_suite("online-mind2web")), 300)
        json_path = self.root / "ids.json"
        json_path.write_text(json.dumps({"tasks": [{"id": "a"}, {"id": "b"}]}))
        self.assertEqual(load_task_ids(json_path), ["a", "b"])
        jsonl_path = self.root / "ids.jsonl"
        jsonl_path.write_text('{"task_id":"x"}\n{"task_id":"y"}\n')
        self.assertEqual(load_task_ids(jsonl_path), ["x", "y"])
        text_path = self.root / "ids.txt"
        text_path.write_text("one\ntwo\n", encoding="utf-8")
        self.assertEqual(load_task_ids(text_path), ["one", "two"])

    def test_bootstrap_plan_and_manifest(self):
        plan = plan_bootstrap(
            "mind2web2",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            run_id="run-1",
        )
        self.assertIn("Mind2Web-2", plan["checkout"])
        result = bootstrap(
            "mind2web2",
            run_id="run-1",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            execute=False,
        )
        manifest = result["manifest"]
        self.assertEqual(manifest["track"], "official_candidate")
        self.assertIsNone(manifest["official_score"])
        self.assertTrue((self.root / "drive" / "run-1" / "run_manifest.json").is_file())
        # second call loads the same manifest instead of overwriting it
        again = bootstrap(
            "mind2web2",
            run_id="run-1",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            execute=False,
        )
        self.assertEqual(again["manifest"]["run_id"], "run-1")

    def test_artifact_status_and_plan(self):
        store = RunStore(self.root / "run")
        store.create_run(
            run_id="r",
            suite="mind2web2",
            track="official_candidate",
            code={},
            dataset={},
            runtime={},
            agent={},
            judge={},
        )
        status = artifact_status(
            "mind2web2",
            "ad_patent",
            artifacts_root=self.root / "run",
            agent_name="agent",
            answers_per_task=3,
        )
        self.assertFalse(status["ready"])
        answer_dir = self.root / "run" / "answers" / "agent" / "ad_patent"
        answer_dir.mkdir(parents=True)
        for index in range(1, 4):
            (answer_dir / f"answer_{index}.md").write_text("answer", encoding="utf-8")
        status = artifact_status(
            "mind2web2",
            "ad_patent",
            artifacts_root=self.root / "run",
            agent_name="agent",
            answers_per_task=3,
        )
        self.assertTrue(status["ready"])
        plan = plan_scorer_shard(
            store,
            suite="mind2web2",
            task_ids=["ad_patent"],
            artifacts_root=self.root / "run",
            agent_name="agent",
            answers_per_task=3,
            shard_size=1,
        )
        self.assertTrue(plan[0]["artifacts"]["ready"])
        self.assertIn("run_eval.py", plan[0]["command"])
        self.assertFalse((self.root / "run" / "tasks.jsonl").exists())

    def test_online_plan_redacts_api_key(self):
        store = RunStore(self.root / "online-run")
        task_id = task_ids_for_suite("online-mind2web")[0]
        plan = plan_scorer_shard(
            store,
            suite="online-mind2web",
            task_ids=[task_id],
            artifacts_root=self.root / "online-run",
            agent_name="agent",
            shard_size=1,
        )
        self.assertIn("--api_key", plan[0]["command"])
        key_index = plan[0]["command"].index("--api_key")
        self.assertEqual(plan[0]["command"][key_index + 1], "<redacted>")
        result = run_scorer_shard(
            store,
            suite="online-mind2web",
            task_ids=[task_id],
            artifacts_root=self.root / "online-run",
            agent_name="agent",
            shard_size=1,
            execute=False,
        )
        self.assertFalse(result["executed"])


if __name__ == "__main__":
    unittest.main()