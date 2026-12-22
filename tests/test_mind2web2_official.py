"""Mind2Web 2 official Colab pilot wiring (no network/API/GPU calls)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import scorer  # noqa: E402
from benchloop.colab.bootstrap import (  # noqa: E402
    BootstrapBlockedError,
    bootstrap,
    suite_pin,
    verify_upstream_pin_before_audit,
)
from benchloop.colab.checkpoint import RunStore  # noqa: E402
from benchloop.colab.mind2web2_official import (  # noqa: E402
    MIND2WEB2_ANSWERS_PER_TASK,
    MIND2WEB2_FULL_TASK_COUNT,
    MIND2WEB2_PRIVATE_TASK_COUNT,
    MIND2WEB2_SHARD_COUNT,
    build_shard_plan,
    check_mind2web2_official_prerequisites,
    collect_mind2web2_evidence_hashes,
    finalize_mind2web2_official_run,
    load_official_task_manifest,
    load_run_official_task_manifest,
    normalize_task_ids,
    parse_mind2web2_official_summary,
    prepare_official_task_manifest,
    validate_mind2web2_answers,
    validate_shard_plan,
)
from benchloop.colab.mind2web2_rollout import (  # noqa: E402
    run_mind2web2_rollout,
    run_rollout_answer,
)
from benchloop.colab.runners import (  # noqa: E402
    artifact_status,
    official_task_ids_for_suite,
    run_scorer_shard,
    task_ids_for_suite,
)


def _ids(count: int) -> list[str]:
    return [f"official_task_{index:03d}" for index in range(count)]


def _write_manifest(path: Path, ids: list[str]) -> Path:
    path.write_text(json.dumps({"task_ids": ids}), encoding="utf-8")
    return path


def _write_answers(
    run_dir: Path,
    agent: str,
    task_ids: list[str],
    *,
    answers_per_task: int = 3,
    content: str = "answer body",
) -> None:
    for task_id in task_ids:
        folder = run_dir / "answers" / agent / task_id
        folder.mkdir(parents=True, exist_ok=True)
        for index in range(1, answers_per_task + 1):
            (folder / f"answer_{index}.md").write_text(
                f"{content} {task_id} {index}\n", encoding="utf-8"
            )


def _write_summary(
    run_dir: Path,
    agent: str,
    task_ids: list[str],
    *,
    avg_score: float = 0.5,
    success_rate: float = 0.4,
    pass_at_3: float = 0.6,
    num_tasks: int | None = None,
    num_runs: int = 3,
    omit_metrics: tuple[str, ...] = (),
    omit_tasks: tuple[str, ...] = (),
    task_answer_count: int = 3,
    create_task_summaries: bool = True,
) -> Path:
    agent_dir = run_dir / "eval_results" / agent
    agent_dir.mkdir(parents=True, exist_ok=True)
    tasks: dict[str, dict] = {}
    for task_id in task_ids:
        if task_id in omit_tasks:
            continue
        answers = [
            {
                "answer_name": f"answer_{index}.md",
                "score": 0.5,
                "success": index == 1,
                "word_count": 3,
            }
            for index in range(1, task_answer_count + 1)
        ]
        tasks[task_id] = {
            "answers": answers,
            "best_score": 0.5,
            "avg_score": 0.5,
            "pass": True,
        }
        if create_task_summaries:
            task_dir = agent_dir / task_id
            task_dir.mkdir(parents=True, exist_ok=True)
            (task_dir / "summary.json").write_text(
                json.dumps(
                    [
                        {
                            "answer_name": row["answer_name"],
                            "score": row["score"],
                            "status": "success",
                            "success": row["success"],
                        }
                        for row in answers
                    ],
                    indent=2,
                ),
                encoding="utf-8",
            )
    summary: dict = {
        "agent_name": agent,
        "num_tasks": len(task_ids) if num_tasks is None else num_tasks,
        "num_runs": num_runs,
        "avg_score": avg_score,
        "avg_score_std": 0.0,
        "success_rate": success_rate,
        "success_rate_std": 0.0,
        "avg_answer_word_count": 3.0,
        "avg_answer_word_count_std": 0.0,
        "per_run": {
            f"answer_{index}.md": {
                "num_tasks": len(task_ids),
                "avg_score": avg_score,
                "success_rate": success_rate,
                "avg_word_count": 3.0,
            }
            for index in range(1, num_runs + 1)
        },
        "tasks": tasks,
    }
    if num_runs == 3:
        summary["pass_at_3"] = pass_at_3
    else:
        summary[f"pass_at_{num_runs}"] = pass_at_3
    for key in omit_metrics:
        summary.pop(key, None)
    path = agent_dir / "summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return path


def _clean_git_repo(path: Path) -> str:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(path), "init"], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@example.test"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(path), "config", "user.name", "Test User"],
        check=True,
        capture_output=True,
        text=True,
    )
    (path / "README.md").write_text("clean repo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "README.md"], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(path), "commit", "-m", "init"],
        check=True,
        capture_output=True,
        text=True,
    )
    completed = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def _make_store(
    run_dir: Path,
    *,
    benchmark_commit: str,
    suite: str = "mind2web2",
    agent_name: str = "agent",
) -> RunStore:
    pin = suite_pin("mind2web2")
    store = RunStore(run_dir)
    store.create_run(
        run_id="official-pilot",
        suite=suite,
        track="official_candidate",
        code={
            "benchmark_commit": benchmark_commit,
            "upstream_repo": pin["repo"],
            "upstream_commit": pin["commit"],
        },
        dataset={"hf_repo": pin["dataset"], "revision": pin["dataset_revision"]},
        runtime={"provider": "test"},
        agent={"name": agent_name, "answers_per_task": 3},
        judge={"mode": "official_api", "model": "gpt-6-luna"},
    )
    store.update_manifest(
        audit_passed=True,
        official_candidate=True,
        official=False,
        promoted=False,
        eval_reference_date="2026-12-21",
    )
    return store


class Mind2Web2ScorerPortability(unittest.TestCase):
    def test_windows_default_and_linux_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Mind2Web-2"
            (root / ".venv" / "bin").mkdir(parents=True)
            (root / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
            contract = scorer.scorer_entry("mind2web2")
            required = (
                "--answer_folder",
                "--eval_scripts_root",
                "--eval_results_root",
                "--cache_root",
                "--eval_version",
            )
            with mock.patch("benchloop.scorer.os.name", "nt"):
                default_cmd = scorer.render_scorer_command(
                    "mind2web2", agent_name="a", task_id="t", env={}
                )
                self.assertEqual(default_cmd[:4], ["uv", "run", "python", "run_eval.py"])
                self.assertEqual(
                    scorer.resolve_scorer_cwd("mind2web2", env={}), contract["cwd"]
                )
            for flag in required:
                self.assertIn(flag, default_cmd)
            self.assertEqual(default_cmd[default_cmd.index("--eval_version") + 1], "2025_10_23")

            env = {"BENCHLOOP_MIND2WEB2_ROOT": str(root)}
            override = scorer.render_scorer_command(
                "mind2web2", agent_name="a", task_id="t", env=env
            )
            self.assertEqual(override[0], str(root / ".venv" / "bin" / "python"))
            self.assertEqual(override[1], "run_eval.py")
            for flag in required:
                self.assertIn(flag, override)
            self.assertEqual(scorer.resolve_scorer_cwd("mind2web2", env=env), str(root))

            no_venv = Path(tmp) / "plain"
            no_venv.mkdir()
            plain = scorer.render_scorer_command(
                "mind2web2",
                agent_name="a",
                task_id="t",
                env={"BENCHLOOP_MIND2WEB2_ROOT": str(no_venv)},
            )
            self.assertEqual(plain[:4], ["uv", "run", "python", "run_eval.py"])

    def test_contract_has_required_args_and_gate(self):
        entry = scorer.scorer_entry("mind2web2")
        self.assertEqual(entry["status"], "blocked_gated")
        self.assertEqual(entry["prerequisite_gate"], "mind2web2_official_v1")
        self.assertEqual(entry["cwd"], "C:\\Users\\HP\\bench\\Mind2Web-2")
        self.assertIn("cwd_posix", entry)
        self.assertEqual(entry["defaults"]["eval_version"], "2025_10_23")
        for key in ("command", "command_posix"):
            for flag in (
                "--answer_folder",
                "--eval_scripts_root",
                "--eval_results_root",
                "--cache_root",
                "--eval_version",
            ):
                self.assertIn(flag, entry[key])

    def test_manifest_env_and_required_args_are_passed_to_subprocess(self):
        captured = {}

        def fake_run(argv, **kwargs):
            captured["argv"] = argv
            captured.update(kwargs)
            return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")

        context = {
            "prerequisites": {"passed": True, "reason": "test"},
            "answer_folder": "/run/answers",
            "eval_scripts_root": "/root/eval_scripts",
            "eval_results_root": "/run/eval_results",
            "cache_root": "/run/cache",
            "eval_version": "2025_10_23",
            "eval_reference_date": "2026-01-02",
            "judge_model": "gpt-6-luna",
            "overlay_root": "/work/overlay",
            "upstream_root": "/root",
        }
        with mock.patch("benchloop.scorer.subprocess.run", side_effect=fake_run):
            result = scorer.run_official_scorer(
                "mind2web2",
                agent_name="agent",
                task_id="task_001",
                cwd="/root",
                env={
                    "OPENAI_API_KEY": "sk-test-value",
                    "BENCHLOOP_MIND2WEB2_ROOT": "/root",
                },
                context=context,
                timeout=5,
            )
        self.assertTrue(result["ok"])
        argv = captured["argv"]
        self.assertEqual(argv[:4], ["uv", "run", "python", "run_eval.py"])
        for flag in (
            "--answer_folder",
            "--eval_scripts_root",
            "--eval_results_root",
            "--cache_root",
            "--eval_version",
        ):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--eval_version") + 1], "2025_10_23")
        self.assertEqual(captured["cwd"], "/root")
        env = captured["env"]
        self.assertEqual(env["MIND2WEB2_EVAL_DATE"], "2026-01-02")
        self.assertEqual(env["MIND2WEB2_JUDGE_MODEL"], "gpt-6-luna")
        self.assertEqual(env["MIND2WEB2_OVERLAY_ROOT"], "/work/overlay")
        self.assertIn("/work/overlay", env["PYTHONPATH"].split(os.pathsep))
        self.assertIn("/root", env["PYTHONPATH"].split(os.pathsep))
        self.assertNotIn("sk-test-value", " ".join(argv))

    def test_blocked_gated_fails_closed_and_launch_errors_are_caught(self):
        with mock.patch("benchloop.scorer.subprocess.run", side_effect=AssertionError("must not run")):
            blocked = scorer.run_official_scorer(
                "mind2web2",
                agent_name="a",
                task_id="t",
                env={"OPENAI_API_KEY": "sk-test"},
                context={},
            )
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["blocked"], "blocked_gated")
        self.assertFalse(blocked["gate"]["passed"])

        with mock.patch(
            "benchloop.scorer.subprocess.run",
            side_effect=FileNotFoundError("missing scorer executable"),
        ):
            launch = scorer.run_official_scorer(
                "online-mind2web",
                agent_name="a",
                task_id="b7258ee0",
                env={"OPENAI_API_KEY": "sk-test"},
                context={"prerequisites": {"passed": True, "reason": "test"}},
                timeout=5,
            )
        self.assertFalse(launch["ok"])
        self.assertEqual(launch["blocked"], "launch_error")
        self.assertIn("FileNotFoundError", launch["reason"])

        with mock.patch("benchloop.scorer.subprocess.run", side_effect=AssertionError("must not run")):
            design_only = scorer.run_official_scorer(
                "minecraft", agent_name="a", task_id="t", env={}, context={}
            )
        self.assertFalse(design_only["ok"])
        self.assertIn(design_only["blocked"], {"command_error", "blocked_gated"})


class Mind2Web2ManifestShardsAnswers(unittest.TestCase):
    def test_official_manifest_coverage_and_shards(self):
        private = _ids(MIND2WEB2_PRIVATE_TASK_COUNT)
        full = _ids(MIND2WEB2_FULL_TASK_COUNT)
        info = normalize_task_ids(private)
        self.assertEqual(info["coverage"], "private_120")
        self.assertEqual(normalize_task_ids(full)["coverage"], "full_130")
        with self.assertRaises(ValueError):
            normalize_task_ids(private + [private[0]])
        with self.assertRaises(ValueError):
            normalize_task_ids(private[:-1])
        with self.assertRaises(ValueError):
            normalize_task_ids(private[:-1] + ["../escape"])
        with self.assertRaises(ValueError):
            normalize_task_ids(private, coverage="full")

        for ids, label in ((private, "private_120"), (full, "full_130")):
            plan = build_shard_plan(ids)
            self.assertEqual(plan["coverage"], label)
            self.assertEqual(plan["shard_count"], MIND2WEB2_SHARD_COUNT)
            self.assertEqual(len(plan["shards"]), 7)
            self.assertTrue(all(0 < len(row["task_ids"]) <= 20 for row in plan["shards"]))
            self.assertEqual(sum(len(row["task_ids"]) for row in plan["shards"]), len(ids))
            self.assertEqual(validate_shard_plan(plan, ids), [])
            broken = [dict(row) for row in plan["shards"]]
            broken[0] = {**broken[0], "task_ids": broken[0]["task_ids"] + broken[1]["task_ids"][:1]}
            self.assertTrue(validate_shard_plan(broken, ids))
            self.assertTrue(validate_shard_plan(plan["shards"][:6], ids))
            oversized = [dict(row) for row in plan["shards"]]
            oversized[0] = {**oversized[0], "task_ids": ids[:21]}
            self.assertTrue(validate_shard_plan(oversized, ids))

    def test_prepare_and_load_task_manifest_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = _ids(120)
            source = _write_manifest(root / "supplied.json", ids)
            run_dir = root / "run"
            prepared = prepare_official_task_manifest(source, run_dir)
            self.assertEqual(prepared["task_count"], 120)
            self.assertTrue((run_dir / "task_ids.json").is_file())
            self.assertTrue((run_dir / "shard_plan.json").is_file())
            loaded = load_run_official_task_manifest(run_dir)
            self.assertEqual(loaded["task_ids"], ids)
            self.assertEqual(len(loaded["shard_plan"]["shards"]), 7)
            self.assertEqual(
                official_task_ids_for_suite("mind2web2", source), ids
            )
            self.assertEqual(len(task_ids_for_suite("mind2web2")), 10)
            self.assertEqual(
                task_ids_for_suite("mind2web2", official=True, manifest_path=source),
                ids,
            )
            with self.assertRaises(ValueError):
                task_ids_for_suite("mind2web2", official=True)
            with self.assertRaises(ValueError):
                load_official_task_manifest(
                    _write_manifest(root / "bad.json", ids[:10])
                )

    def test_answer_validation_requires_three_nonempty_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_ids = ["task_a", "task_b"]
            _write_answers(root, "agent", task_ids)
            answers_root = root / "answers"
            report = validate_mind2web2_answers(answers_root, "agent", task_ids)
            self.assertTrue(report["ok"])
            self.assertEqual(report["expected_answers"], 6)
            (root / "answers" / "agent" / "task_a" / "answer_2.md").unlink()
            missing = validate_mind2web2_answers(answers_root, "agent", task_ids)
            self.assertFalse(missing["ok"])
            self.assertTrue(any("answer_2.md" in path for path in missing["missing"]))
            _write_answers(root, "agent", ["task_a"])
            (root / "answers" / "agent" / "task_a" / "answer_3.md").write_text("  \n", encoding="utf-8")
            empty = validate_mind2web2_answers(answers_root, "agent", task_ids)
            self.assertFalse(empty["ok"])
            self.assertTrue(any("answer_3.md" in path for path in empty["empty"]))
            two = validate_mind2web2_answers(answers_root, "agent", task_ids, answers_per_task=2)
            self.assertTrue(two["ok"])
            status = artifact_status(
                "mind2web2",
                "task_b",
                artifacts_root=root,
                agent_name="agent",
                answers_per_task=3,
            )
            self.assertTrue(status["ready"])
            (root / "answers" / "agent" / "task_b" / "answer_1.md").write_text("", encoding="utf-8")
            bad = artifact_status(
                "mind2web2",
                "task_b",
                artifacts_root=root,
                agent_name="agent",
                answers_per_task=3,
            )
            self.assertFalse(bad["ready"])
            self.assertTrue(bad["empty"])


class Mind2Web2SummaryAndRecording(unittest.TestCase):
    def _build_full_run(self, base: Path):
        repo = base / "benchmark_repo"
        head = _clean_git_repo(repo)
        run_dir = base / "run"
        store = _make_store(run_dir, benchmark_commit=head)
        ids = _ids(MIND2WEB2_PRIVATE_TASK_COUNT)
        source = _write_manifest(base / "task_ids_source.json", ids)
        prepare_official_task_manifest(source, run_dir)
        _write_answers(run_dir, "agent", ids)
        summary = _write_summary(run_dir, "agent", ids)
        upstream = base / "Mind2Web-2"
        (upstream / "eval_scripts").mkdir(parents=True)
        return {
            "repo": repo,
            "head": head,
            "run_dir": run_dir,
            "store": store,
            "ids": ids,
            "source": source,
            "summary": summary,
            "upstream": upstream,
        }

    def _pin_ok(self):
        pin = suite_pin("mind2web2")
        return mock.patch(
            "benchloop.colab.mind2web2_official.verify_upstream_pin",
            return_value={
                "ok": True,
                "verified": True,
                "clean": True,
                "head": pin["commit"],
                "expected_commit": pin["commit"],
                "reason": "test pin ok",
            },
        )

    def test_parse_summary_requires_full_coverage_metrics_and_three_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ids = _ids(120)
            run_dir = base / "run"
            valid = _write_summary(run_dir, "agent", ids)
            parsed = parse_mind2web2_official_summary(
                valid, expected_task_ids=ids, agent_name="agent"
            )
            self.assertEqual(parsed["metrics"]["avg_score"], 0.5)
            self.assertEqual(parsed["metrics"]["success_rate"], 0.4)
            self.assertEqual(parsed["metrics"]["pass_at_3"], 0.6)
            self.assertEqual(parsed["num_tasks"], 120)
            self.assertEqual(parsed["answers_per_task"], 3)
            self.assertEqual(parsed["summary_sha256"], hashlib.sha256(valid.read_bytes()).hexdigest())

            cases = [
                ("subset", _write_summary(base / "subset", "agent", ids[:10])),
                (
                    "missing_metric",
                    _write_summary(base / "missing_metric", "agent", ids, omit_metrics=("pass_at_3",)),
                ),
                (
                    "missing_task",
                    _write_summary(base / "missing_task", "agent", ids, omit_tasks=(ids[0],)),
                ),
                (
                    "missing_answer",
                    _write_summary(base / "missing_answer", "agent", ids, task_answer_count=2),
                ),
                (
                    "wrong_runs",
                    _write_summary(base / "wrong_runs", "agent", ids, num_runs=2),
                ),
            ]
            for name, path in cases:
                with self.subTest(name=name):
                    with self.assertRaises(ValueError):
                        parse_mind2web2_official_summary(
                            path, expected_task_ids=ids, agent_name="agent"
                        )
            with self.assertRaises(ValueError):
                parse_mind2web2_official_summary(
                    _write_summary(base / "subset_expected", "agent", ids[:10]),
                    expected_task_ids=ids[:10],
                    agent_name="agent",
                )

    def test_finalize_dry_run_then_records_only_with_full_valid_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = self._build_full_run(base)
            with self._pin_ok():
                dry = finalize_mind2web2_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    execute=False,
                )
            self.assertFalse(dry["recorded"])
            self.assertTrue(dry["would_record"])
            self.assertFalse(dry["official"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])
            self.assertFalse((fixture["run_dir"] / "scorer" / "mind2web2_official_evidence.json").exists())

            with self._pin_ok():
                recorded = finalize_mind2web2_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    execute=True,
                )
            self.assertTrue(recorded["recorded"])
            self.assertTrue(recorded["official"])
            self.assertEqual(recorded["official_score"], 0.5)
            self.assertTrue(recorded["official_leaderboard"])
            manifest = fixture["store"].load_manifest()
            self.assertEqual(manifest["official_score"], 0.5)
            self.assertTrue(manifest["official_leaderboard"])
            self.assertTrue(manifest["official"])
            self.assertTrue(manifest["official_loop_r"]["promoted"])
            self.assertFalse(manifest["official_loop_r"]["blocked"])
            evidence_path = Path(recorded["evidence_path"])
            self.assertTrue(evidence_path.is_file())
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            self.assertEqual(evidence["metrics"]["avg_score"], 0.5)
            self.assertEqual(
                evidence["summary_sha256"],
                hashlib.sha256(fixture["summary"].read_bytes()).hexdigest(),
            )
            self.assertEqual(len(evidence["evidence_hashes"]), 1 + 120 + 360)
            self.assertEqual(
                manifest["official_score_evidence_sha256"],
                hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
            )

    def test_finalize_failures_leave_official_false_and_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = self._build_full_run(base)
            # 1) dirty benchmark repo
            (fixture["repo"] / "uncommitted.txt").write_text("dirty\n", encoding="utf-8")
            with self._pin_ok():
                dirty = finalize_mind2web2_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    execute=True,
                )
            self.assertFalse(dirty["recorded"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])
            self.assertFalse(manifest["official_loop_r"]["promoted"])
            self.assertTrue(manifest["official_loop_r"]["blocked"])
            self.assertTrue(manifest["official_blocked_reason"])

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = self._build_full_run(base)
            # 2) missing one required answer file
            (fixture["run_dir"] / "answers" / "agent" / fixture["ids"][0] / "answer_3.md").unlink()
            with self._pin_ok():
                blocked = finalize_mind2web2_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    execute=True,
                )
            self.assertFalse(blocked["recorded"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = self._build_full_run(base)
            # 3) missing summary metric / subset summary
            _write_summary(fixture["run_dir"], "agent", fixture["ids"], omit_metrics=("pass_at_3",))
            with self._pin_ok():
                bad_summary = finalize_mind2web2_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    execute=True,
                )
            self.assertFalse(bad_summary["recorded"])
            self.assertIn("pass_at_3", bad_summary["reason"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])

    def test_gate_requires_api_key_pin_and_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = self._build_full_run(base)
            with self._pin_ok():
                ok = check_mind2web2_official_prerequisites(
                    fixture["store"],
                    task_ids=fixture["ids"][:2],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                )
                self.assertTrue(ok["passed"], ok["reason"])
                no_key = check_mind2web2_official_prerequisites(
                    fixture["store"],
                    task_ids=fixture["ids"][:2],
                    agent_name="agent",
                    env={},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                )
                self.assertFalse(no_key["passed"])
                self.assertIn("OPENAI_API_KEY", no_key["reason"])
                subset = check_mind2web2_official_prerequisites(
                    fixture["store"],
                    task_ids=fixture["ids"][:2],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                )
                self.assertTrue(subset["passed"])
                unknown = check_mind2web2_official_prerequisites(
                    fixture["store"],
                    task_ids=["not_in_manifest"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                )
                self.assertFalse(unknown["passed"])
                self.assertIn("not in official manifest", unknown["reason"])

    def test_runner_blocks_gated_scorer_and_records_launch_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run_dir = base / "run"
            store = _make_store(run_dir, benchmark_commit="deadbeef")
            ids = ["task_a"]
            second_ids = ["task_b"]
            _write_answers(run_dir, "agent", ids + second_ids)
            with mock.patch(
                "benchloop.colab.runners.check_mind2web2_official_prerequisites",
                return_value={
                    "passed": False,
                    "reason": "missing required environment: OPENAI_API_KEY",
                    "checks": {},
                    "errors": ["missing required environment: OPENAI_API_KEY"],
                },
            ), mock.patch(
                "benchloop.colab.runners.run_official_scorer",
                side_effect=AssertionError("gated scorer must not run"),
            ):
                result = run_scorer_shard(
                    store,
                    suite="mind2web2",
                    task_ids=ids,
                    artifacts_root=run_dir,
                    agent_name="agent",
                    answers_per_task=3,
                    shard_size=1,
                    execute=True,
                    env={},
                )
            self.assertFalse(result["executed"])
            self.assertEqual(result["blocked"], "blocked_gated")
            self.assertEqual(result["results"][0]["status"], "blocked")
            row = store.read_tasks()[-1]
            self.assertEqual(row["status"], "blocked")
            self.assertIsNone(row["score"])
            manifest = store.load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])

            # Launch errors are caught and recorded as blocked/error, not a crash.
            with mock.patch(
                "benchloop.colab.runners.check_mind2web2_official_prerequisites",
                return_value={"passed": True, "reason": "test gate", "checks": {}, "errors": []},
            ), mock.patch(
                "benchloop.colab.runners.run_official_scorer",
                return_value={
                    "suite": "mind2web2",
                    "argv": [],
                    "ok": False,
                    "blocked": "launch_error",
                    "reason": "failed to launch scorer (FileNotFoundError): missing",
                    "returncode": None,
                    "stdout": "",
                    "stderr": "",
                },
            ):
                launch = run_scorer_shard(
                    store,
                    suite="mind2web2",
                    task_ids=second_ids,
                    artifacts_root=run_dir,
                    agent_name="agent",
                    answers_per_task=3,
                    shard_size=1,
                    execute=True,
                    env={"OPENAI_API_KEY": "sk-test"},
                )
            self.assertTrue(launch["executed"])
            self.assertEqual(launch["results"][0]["status"], "blocked")
            self.assertEqual(store.read_tasks()[-1]["status"], "blocked")
            self.assertIsNone(store.load_manifest()["official_score"])


class BootstrapPinAndSemantics(unittest.TestCase):
    def test_verify_pin_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp) / "checkout"
            head = _clean_git_repo(checkout)
            pin = suite_pin("mind2web2")
            ok = verify_upstream_pin_before_audit(
                checkout, {"commit": head}, execute=False
            )
            self.assertTrue(ok["verified"])
            self.assertFalse(ok["blocked"])
            mismatch = verify_upstream_pin_before_audit(
                checkout, {"commit": "0" * 40}, execute=False
            )
            self.assertTrue(mismatch["blocked"])
            self.assertEqual(mismatch["status"], "mismatch")

    def test_bootstrap_pin_checked_before_audit_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            checkout = base / "work" / "Mind2Web-2"
            _clean_git_repo(checkout)
            with mock.patch(
                "benchloop.colab.bootstrap.audit_mind2web2_eval_scripts",
                side_effect=AssertionError("audit must not run before pin verification"),
            ):
                with self.assertRaises(BootstrapBlockedError):
                    bootstrap(
                        "mind2web2",
                        run_id="pin-fail",
                        work_root=base / "work",
                        drive_root=base / "drive",
                        execute=True,
                        env={"MIND2WEB2_EVAL_DATE": "2026-01-02"},
                    )
            manifest = RunStore(base / "drive" / "pin-fail").load_manifest()
            self.assertFalse(manifest["official"])
            self.assertFalse(manifest["official_loop_r"]["promoted"])
            self.assertTrue(manifest["official_loop_r"]["blocked"])
            self.assertFalse(manifest["pin_verification"]["verified"])
            self.assertTrue(manifest["pin_verification"]["blocked"])

    def test_bootstrap_plan_mode_never_sets_official_or_promoted(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            checkout = base / "work" / "Mind2Web-2"
            (checkout / "eval_scripts").mkdir(parents=True)
            result = bootstrap(
                "mind2web2",
                run_id="plan-clean",
                work_root=base / "work",
                drive_root=base / "drive",
                execute=False,
                env={"MIND2WEB2_EVAL_DATE": "2026-01-02"},
            )
            manifest = result["manifest"]
            self.assertTrue(manifest["official_candidate"])
            self.assertTrue(manifest["audit_passed"])
            self.assertFalse(manifest["official"])
            self.assertFalse(manifest["promoted"])
            self.assertFalse(manifest["official_loop_r"]["promoted"])
            self.assertFalse(manifest["official_loop_r_blocked"])
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])


class Mind2Web2RolloutBridge(unittest.TestCase):
    def _run_fixture(self, base: Path):
        run_dir = base / "run"
        ids = _ids(120)
        source = _write_manifest(base / "manifest.json", ids)
        prepare_official_task_manifest(source, run_dir)
        return run_dir, ids

    def test_missing_agent_command_fails_closed_without_fabricating(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir, ids = self._run_fixture(Path(tmp))
            result = run_mind2web2_rollout(
                run_dir,
                agent_name="agent",
                task_ids=[ids[0]],
                env={},
                execute=True,
            )
            self.assertFalse(result["executed"])
            self.assertFalse(result["ok"])
            self.assertEqual(result["blocked"], "missing_agent_command")
            self.assertFalse((run_dir / "answers").exists())

    def test_command_bridge_writes_three_answers_and_hides_prompt_from_argv(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run_dir, ids = self._run_fixture(base)
            script = base / "fake_agent.py"
            argv_log = base / "argv_log.json"
            script.write_text(
                "import json, sys\n"
                f"open({str(argv_log)!r}, 'w', encoding='utf-8').write(json.dumps(sys.argv))\n"
                "context = json.loads(sys.stdin.read())\n"
                "print(f\"answer {context['answer_index']} for {context['task_id']}\")\n",
                encoding="utf-8",
            )
            command = [sys.executable, str(script)]
            result = run_mind2web2_rollout(
                run_dir,
                agent_name="agent",
                task_ids=[ids[0]],
                command=command,
                env={"OPENAI_API_KEY": "sk-supersecretvalue123"},
                execute=True,
                task_metadata={ids[0]: {"instruction": "SECRET_PROMPT_TEXT"}},
            )
            self.assertTrue(result["executed"])
            self.assertTrue(result["ok"], result)
            for index in range(1, 4):
                path = run_dir / "answers" / "agent" / ids[0] / f"answer_{index}.md"
                self.assertTrue(path.is_file())
                self.assertIn(f"answer {index}", path.read_text(encoding="utf-8"))
            logged_argv = json.loads(argv_log.read_text(encoding="utf-8"))
            self.assertEqual(logged_argv, [str(script)])
            self.assertNotIn(ids[0], " ".join(logged_argv))
            self.assertNotIn("SECRET_PROMPT_TEXT", " ".join(logged_argv))
            serialized = json.dumps(result)
            self.assertNotIn("sk-supersecretvalue123", serialized)

    def test_bridge_redacts_secret_in_error_and_validates_empty_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run_dir, ids = self._run_fixture(base)
            failing = base / "failing_agent.py"
            failing.write_text(
                "import os, sys\n"
                "sys.stderr.write('failed with ' + os.environ['OPENAI_API_KEY'])\n"
                "sys.exit(3)\n",
                encoding="utf-8",
            )
            secret = "sk-shouldnotleak123456"
            error = run_rollout_answer(
                task_id=ids[0],
                answer_index=1,
                answers_root=run_dir / "answers",
                agent_name="agent",
                command=[sys.executable, str(failing)],
                env={"OPENAI_API_KEY": secret},
                timeout_s=10,
            )
            self.assertEqual(error["status"], "error")
            self.assertNotIn(secret, json.dumps(error))
            self.assertIn("<redacted>", error["error"])

            empty = base / "empty_agent.py"
            empty.write_text("pass\n", encoding="utf-8")
            empty_result = run_rollout_answer(
                task_id=ids[0],
                answer_index=1,
                answers_root=run_dir / "answers",
                agent_name="agent",
                command=[sys.executable, str(empty)],
                env={},
                timeout_s=10,
            )
            self.assertEqual(empty_result["status"], "error")
            self.assertEqual(empty_result["blocked"], "empty_answer")


class NotebookWiring(unittest.TestCase):
    def test_notebooks_use_official_manifest_and_plan_defaults(self):
        nb2 = json.loads((ROOT / "notebooks" / "02_mind2web2_shard.ipynb").read_text(encoding="utf-8"))
        nb4 = json.loads((ROOT / "notebooks" / "04_aggregate.ipynb").read_text(encoding="utf-8"))
        text2 = "\n".join("".join(cell.get("source", [])) for cell in nb2["cells"])
        text4 = "\n".join("".join(cell.get("source", [])) for cell in nb4["cells"])
        for needle in (
            "prepare_official_task_manifest",
            "load_run_official_task_manifest",
            "run_mind2web2_rollout",
            "run_scorer_shard",
            "shard_size=20",
            "execute=False",
            "MIND2WEB2_ANSWERS_PER_TASK",
        ):
            self.assertIn(needle, text2)
        for needle in (
            "finalize_mind2web2_official_run",
            "RECORD_OFFICIAL = False",
            "execute=RECORD_OFFICIAL",
        ):
            self.assertIn(needle, text4)


if __name__ == "__main__":
    unittest.main()
