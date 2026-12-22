"""Colab bootstrap and official-scorer shard planning (no network calls)."""

import hashlib
import json
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.bootstrap import (  # noqa: E402
    BootstrapBlockedError,
    audit_mind2web2_eval_scripts,
    bootstrap,
    plan_bootstrap,
    suite_pin,
)
from benchloop.colab.checkpoint import RunStore  # noqa: E402
from benchloop.colab.runners import (  # noqa: E402
    artifact_status,
    build_write_interception_config,
    detect_write_risk,
    export_write_interception_policy,
    install_write_interception,
    load_task_ids,
    plan_scorer_shard,
    run_scorer_shard,
    task_ids_for_suite,
    validate_online_mind2web_artifact,
    validate_online_mind2web_result,
)
from benchloop.upstream_guard import UpstreamGuardError  # noqa: E402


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

    # ------------------------------------------------------------------
    # Mind2Web 2 AST audit / overlay patch / dirty worktree / manifest
    # ------------------------------------------------------------------

    def _fake_checkout(self, files: dict[str, str]) -> Path:
        checkout = self.root / "work" / "Mind2Web-2"
        for relative, text in files.items():
            path = checkout / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return checkout

    def test_ast_audit_finds_all_three_patterns_without_executing(self):
        sentinel = self.root / "executed_sentinel.txt"
        checkout = self._fake_checkout(
            {
                "eval_scripts/dev_set/sample.py": (
                    "from pathlib import Path\n"
                    "from datetime import datetime\n"
                    f"Path({str(sentinel)!r}).write_text('executed')\n"
                    "for website_index in len(items):\n"
                    "    pass\n"
                    "judge = 'o4-mini'\n"
                    "year = datetime.now().year\n"
                )
            }
        )
        report = audit_mind2web2_eval_scripts(checkout)
        self.assertTrue(report["scanned"])
        self.assertFalse(report["executed_upstream_code"])
        self.assertFalse(sentinel.exists())
        kinds = {finding["kind"] for finding in report["findings"]}
        self.assertIn("for_in_len_typeerror", kinds)
        self.assertIn("retired_judge_o4_mini", kinds)
        self.assertIn("dynamic_year_period_window", kinds)
        self.assertFalse(report["ok"])
        self.assertTrue(report["blocking"])
        self.assertTrue(report["unresolved_gaps"])

    def test_bootstrap_records_audit_gaps_without_patch(self):
        self._fake_checkout(
            {
                "eval_scripts/dev_set/buy_monitor.py": (
                    "for website_index in len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL]):\n"
                    "    pass\n"
                )
            }
        )
        result = bootstrap(
            "mind2web2",
            run_id="run-nopatch",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            execute=False,
            env={"MIND2WEB2_EVAL_DATE": "2026-02-03"},
        )
        manifest = result["manifest"]
        audit = manifest["upstream_audit"]
        self.assertTrue(audit["scanned"])
        self.assertTrue(audit["findings"])
        self.assertTrue(manifest["unresolved_gaps"])
        self.assertFalse(manifest["official"])
        self.assertTrue(manifest["official_loop_r_blocked"])
        self.assertTrue(manifest["official_loop_r"]["blocked"])
        self.assertFalse(manifest["official_loop_r"]["promoted"])
        self.assertEqual(manifest["eval_reference_date"], "2026-02-03")
        self.assertEqual(manifest["MIND2WEB2_EVAL_DATE"], "2026-02-03")
        self.assertEqual(manifest["judge"]["model"], "gpt-6-luna")
        self.assertEqual(manifest["judge_settings"]["judge_model"], "gpt-6-luna")
        # Original upstream file was not modified.
        original = self.root / "work" / "Mind2Web-2" / "eval_scripts" / "dev_set" / "buy_monitor.py"
        self.assertIn("in len(", original.read_text(encoding="utf-8"))
        # Execute mode fails closed on unresolved findings.
        with self.assertRaises(BootstrapBlockedError):
            bootstrap(
                "mind2web2",
                run_id="run-nopatch",
                work_root=self.root / "work",
                drive_root=self.root / "drive",
                execute=True,
                env={"MIND2WEB2_EVAL_DATE": "2026-02-03"},
            )

    def test_bootstrap_applies_overlay_patch_and_records_hashes_manifest(self):
        checkout = self._fake_checkout(
            {
                "eval_scripts/dev_set/buy_monitor.py": (
                    "for website_index in len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL]):\n"
                    "    pass\n"
                )
            }
        )
        patch = self.root / "fix_buy_monitor.patch"
        patch.write_text(
            "diff --git a/eval_scripts/dev_set/buy_monitor.py b/eval_scripts/dev_set/buy_monitor.py\n"
            "--- a/eval_scripts/dev_set/buy_monitor.py\n"
            "+++ b/eval_scripts/dev_set/buy_monitor.py\n"
            "@@ -1,2 +1,2 @@\n"
            "-for website_index in len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL]):\n"
            "+for website_index in range(len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL])):\n"
            "     pass\n",
            encoding="utf-8",
        )
        result = bootstrap(
            "mind2web2",
            run_id="run-patch",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            execute=False,
            patches=[{"path": patch, "reason": "fix buy_monitor for-in-len crash"}],
            env={"MIND2WEB2_EVAL_DATE": "2026-01-02"},
        )
        manifest = result["manifest"]
        records = manifest["applied_harness_patches"]
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["path"], str(patch))
        self.assertEqual(record["sha256"], hashlib.sha256(patch.read_bytes()).hexdigest())
        self.assertEqual(record["reason"], "fix buy_monitor for-in-len crash")
        self.assertTrue(record["applied"])
        self.assertTrue(record["effective"])
        self.assertEqual(record["status"], "applied")
        self.assertTrue(record["upstream_unchanged"])
        # Upstream original untouched; overlay copy patched.
        original_text = (checkout / "eval_scripts/dev_set/buy_monitor.py").read_text(encoding="utf-8")
        self.assertIn("in len(", original_text)
        overlay = self.root / "work" / "overlays" / "run-patch" / "eval_scripts" / "dev_set" / "buy_monitor.py"
        self.assertIn("range(len(", overlay.read_text(encoding="utf-8"))
        self.assertTrue(manifest["upstream_audit"]["resolved_findings"])
        self.assertFalse(manifest["upstream_audit"]["remaining_findings"])
        self.assertEqual(manifest["eval_reference_date"], "2026-01-02")
        self.assertEqual(manifest["reference_date_source"], "MIND2WEB2_EVAL_DATE")
        self.assertEqual(manifest["judge"]["model"], "gpt-6-luna")
        self.assertEqual(manifest["judge"]["recommended_judge"], "gpt-6-luna")
        self.assertIn("o4-mini", manifest["judge"]["retired_judges"])
        pin = suite_pin("mind2web2")
        self.assertEqual(manifest["code"]["upstream_commit"], pin["commit"])
        self.assertEqual(manifest["code"]["upstream_repo"], pin["repo"])
        self.assertEqual(manifest["code"]["upstream_pin_evidence"]["commit"], pin["commit"])
        self.assertIn("BI-2026-021", manifest["upstream_guard_contract"]["ids"])
        self.assertFalse(manifest["official_loop_r_blocked"])

    def test_bootstrap_rejects_retired_judge_model(self):
        with self.assertRaises(UpstreamGuardError):
            bootstrap(
                "mind2web2",
                run_id="run-retired-judge",
                work_root=self.root / "work",
                drive_root=self.root / "drive",
                execute=False,
                judge_model="o4-mini",
            )

    def _init_dirty_checkout(self) -> Path:
        checkout = self.root / "work" / "Mind2Web-2"
        checkout.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "-C", str(checkout), "init"],
            check=True,
            capture_output=True,
            text=True,
        )
        (checkout / "opencode_edit.py").write_text("# user edit\n", encoding="utf-8")
        return checkout

    def test_dirty_worktree_sets_official_false_and_blocks_execute(self):
        checkout = self._init_dirty_checkout()
        result = bootstrap(
            "mind2web2",
            run_id="run-dirty",
            work_root=self.root / "work",
            drive_root=self.root / "drive",
            execute=False,
        )
        manifest = result["manifest"]
        self.assertFalse(manifest["official"])
        self.assertTrue(manifest["official_loop_r_blocked"])
        self.assertTrue(manifest["dirty_worktree"]["dirty"])
        self.assertTrue(manifest["dirty_worktree"]["blocked"])
        self.assertFalse(manifest["dirty_worktree"]["cleaned"])
        self.assertTrue(
            any("opencode_edit.py" in entry for entry in manifest["dirty_worktree"]["porcelain"])
        )
        # User edit was not silently cleaned/reset.
        self.assertTrue((checkout / "opencode_edit.py").is_file())
        with self.assertRaises(BootstrapBlockedError):
            bootstrap(
                "mind2web2",
                run_id="run-dirty",
                work_root=self.root / "work",
                drive_root=self.root / "drive",
                execute=True,
            )
        manifest = RunStore(self.root / "drive" / "run-dirty").load_manifest()
        self.assertFalse(manifest["official"])
        self.assertTrue(manifest["official_loop_r_blocked"])
        self.assertTrue((checkout / "opencode_edit.py").is_file())

    # ------------------------------------------------------------------
    # Online-Mind2Web v2 prevalidation
    # ------------------------------------------------------------------

    def _online_result(self, task_id: str = "abc123def456") -> dict:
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
                    "thought": "Navigate to the site.",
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

    def _write_online_artifact(
        self,
        task_id: str = "abc123def456",
        *,
        result: dict | None = None,
        root_name: str = "online-artifacts",
    ) -> tuple[Path, dict]:
        task_dir = self.root / root_name / "trajectories" / task_id
        trajectory = task_dir / "trajectory"
        trajectory.mkdir(parents=True, exist_ok=True)
        for name in ("0000.png", "0001.png"):
            (trajectory / name).write_bytes(b"png")
        document = result if result is not None else self._online_result(task_id)
        (task_dir / "result.json").write_text(
            json.dumps(document), encoding="utf-8"
        )
        return task_dir, document

    def test_valid_online_mind2web_v2_artifact_passes(self):
        task_dir, _ = self._write_online_artifact()
        report = validate_online_mind2web_artifact(
            "abc123def456", task_dir / "result.json"
        )
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["errors"], [])
        status = artifact_status(
            "online-mind2web",
            "abc123def456",
            artifacts_root=self.root / "online-artifacts",
            agent_name="agent",
        )
        self.assertTrue(status["ready"])
        self.assertTrue(status["validation"]["valid"])

    def test_online_schema_failures_are_detected(self):
        cases = []

        result = self._online_result()
        result["action_history"][0].pop("thought")
        cases.append(("thought_missing", result, "thought"))

        result = self._online_result()
        result["action_history"][1]["step"] = 2
        cases.append(("step_gap", result, "contiguous"))

        result = self._online_result()
        result["action_history"][0]["url"] = None
        cases.append(("navigate_url_missing", result, "NAVIGATE"))

        result = self._online_result()
        result["agent_final_answer"] = "Something else."
        cases.append(("final_answer_mismatch", result, "agent_final_answer"))

        result = self._online_result()
        result["schema_version"] = "online-mind2web-v1"
        cases.append(("schema_version", result, "schema_version"))

        result = self._online_result("tasks/abc123def456")
        cases.append(("task_id_slash", result, "task_id"))

        result = self._online_result()
        result["unexpected_extra"] = True
        cases.append(("additional_top_level", result, "additionalProperties"))

        result = self._online_result()
        result["action_history"][0]["extra_step_field"] = 1
        cases.append(("additional_step", result, "additionalProperties"))

        result = self._online_result()
        result["action_history"][0]["screenshot"] = "0001.png"
        result["action_history"][1]["screenshot"] = "0000.png"
        cases.append(("screenshot_order", result, "sort"))

        for name, document, needle in cases:
            with self.subTest(name=name):
                report = validate_online_mind2web_result(
                    document,
                    task_id=document.get("task_id") if name != "task_id_slash" else None,
                    trajectory_dir=self.root / "online-artifacts" / "trajectories" / "abc123def456" / "trajectory",
                )
                self.assertFalse(report["valid"], name)
                self.assertTrue(
                    any(needle.lower() in error.lower() for error in report["errors"]),
                    (name, report["errors"]),
                )

    def test_online_missing_screenshot_and_reference_length_mismatch(self):
        task_dir, document = self._write_online_artifact(root_name="online-missing-shot")
        (task_dir / "trajectory" / "0001.png").unlink()
        report = validate_online_mind2web_artifact("abc123def456", task_dir / "result.json")
        self.assertFalse(report["valid"])
        self.assertTrue(any("missing" in error.lower() for error in report["errors"]))

        # Expected benchmark human reference length mismatch.
        task_dir2, _ = self._write_online_artifact(root_name="online-ref-mismatch")
        report = validate_online_mind2web_artifact(
            "abc123def456",
            task_dir2 / "result.json",
            expected_reference_length=12,
        )
        self.assertFalse(report["valid"])
        self.assertTrue(any("reference_length" in error for error in report["errors"]))

        # Setting reference_length to agent step count is rejected as well.
        result = self._online_result()
        result["reference_length"] = len(result["action_history"])
        report = validate_online_mind2web_result(result, trajectory_dir=task_dir2 / "trajectory")
        self.assertFalse(report["valid"])
        self.assertTrue(any("step count" in error for error in report["errors"]))

    def test_invalid_online_artifact_is_blocked_not_scored_zero(self):
        store = RunStore(self.root / "invalid-online-run")
        store.create_run(
            run_id="invalid-online",
            suite="online-mind2web",
            track="official_candidate",
            code={},
            dataset={},
            runtime={},
            agent={},
            judge={},
        )
        task_id = "badartifact001"
        bad = self._online_result(task_id)
        bad["action_history"][0].pop("thought")
        self._write_online_artifact(
            task_id,
            result=bad,
            root_name="invalid-online-run",
        )
        result = run_scorer_shard(
            store,
            suite="online-mind2web",
            task_ids=[task_id],
            artifacts_root=self.root / "invalid-online-run",
            agent_name="agent",
            shard_size=1,
            execute=True,
        )
        self.assertTrue(result["executed"])
        self.assertEqual(result["results"][0]["status"], "blocked")
        self.assertIsNone(result["results"][0].get("score"))
        rows = store.read_tasks()
        self.assertEqual(rows[-1]["status"], "blocked")
        self.assertIn("invalid Online-Mind2Web v2 artifact", rows[-1]["error"])
        self.assertIsNone(rows[-1].get("score"))

    # ------------------------------------------------------------------
    # Write interception config
    # ------------------------------------------------------------------

    def test_write_interception_config_for_payment_and_personal_info(self):
        cases = [
            ("dillards-1", "Buy a $100 gift card and complete checkout payment at Dillard's", "live_payment"),
            ("dmv-1", "Renew driver's license on the DMV website", "dmv_personal_info"),
            ("bbb-1", "File a complaint with the BBB and enter personal information", "bbb_personal_info"),
        ]
        for task_id, task, expected_category in cases:
            with self.subTest(task_id=task_id):
                risk = detect_write_risk(task_id, task)
                self.assertTrue(risk["high_risk"])
                self.assertIn(expected_category, risk["categories"])
                config = build_write_interception_config(task_id, task)
                self.assertEqual(config["schema"], "colab_write_interception_v1")
                self.assertTrue(config["enabled"])
                self.assertIn("POST", config["block_methods"])
                self.assertEqual(config["route"]["pattern"], "**/*")
                self.assertEqual(config["route"]["action"], "abort")
                self.assertTrue(config["final_state_capture"]["enabled"])
                self.assertIn("fetch", config["init_script"])
                self.assertIn("XMLHttpRequest", config["init_script"])
                self.assertIn("sendBeacon", config["init_script"])
                self.assertIn("BLOCKED_METHODS", config["init_script"])

        policy_path = self.root / "write_policy.json"
        config = build_write_interception_config(
            "dillards-2",
            "Dillard's checkout",
            allow_url_patterns=["https://telemetry.example.test/"],
        )
        export_write_interception_policy(config, policy_path)
        loaded = json.loads(policy_path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["schema"], "colab_write_interception_v1")
        self.assertEqual(loaded["block_methods"], list(config["block_methods"]))

        class FakeRoute:
            def __init__(self, method, url):
                self.request = types.SimpleNamespace(method=method, url=url)
                self.aborted = False
                self.continued = False

            def abort(self, code=None):
                self.aborted = True
                self.code = code

            def continue_(self):
                self.continued = True

        class FakeContext:
            def __init__(self):
                self.routes = []
                self.scripts = []

            def route(self, pattern, handler):
                self.routes.append((pattern, handler))

            def add_init_script(self, script):
                self.scripts.append(script)

        context = FakeContext()
        installed = install_write_interception(context, config)
        self.assertTrue(installed["route_installed"])
        self.assertTrue(installed["init_script_installed"])
        self.assertEqual(context.routes[0][0], "**/*")
        self.assertTrue(context.scripts)
        handler = context.routes[0][1]
        blocked = FakeRoute("POST", "https://www.dillards.com/checkout/payment")
        handler(blocked)
        self.assertTrue(blocked.aborted)
        allowed = FakeRoute("POST", "https://telemetry.example.test/event")
        handler(allowed)
        self.assertTrue(allowed.continued)
        get_route = FakeRoute("GET", "https://www.dillards.com/")
        handler(get_route)
        self.assertTrue(get_route.continued)


if __name__ == "__main__":
    unittest.main()