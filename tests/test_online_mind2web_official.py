"""Online-Mind2Web v2 official Colab wiring (no network/API/GPU calls)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import scorer  # noqa: E402
from benchloop.colab.bootstrap import (  # noqa: E402
    BootstrapBlockedError,
    bootstrap,
    resolve_dataset_revision,
    suite_pin,
)
from benchloop.colab.checkpoint import RunStore  # noqa: E402
from benchloop.colab.online_official import (  # noqa: E402
    ONLINE_MIND2WEB_SHARD_COUNT,
    ONLINE_MIND2WEB_SHARD_SIZE,
    ONLINE_MIND2WEB_TASK_COUNT,
    aggregate_online_mind2web_webjudge_outputs,
    build_online_shard_plan,
    check_online_mind2web_official_prerequisites,
    finalize_online_mind2web_official_run,
    load_online_official_task_manifest,
    load_online_reference_lengths,
    load_run_online_official_task_manifest,
    normalize_online_task_ids,
    online_webjudge_output_filename,
    package_online_mind2web_full_submission,
    parse_online_mind2web_webjudge_output,
    prepare_online_official_task_manifest,
    resolve_online_reference_lengths,
    validate_online_shard_plan,
)
from benchloop.colab.online_rollout import (  # noqa: E402
    install_online_write_interception,
    run_online_mind2web_rollout,
    run_online_rollout_task,
)
from benchloop.colab.preflight import (  # noqa: E402
    collect_preflight,
    online_clean_egress_readiness,
)
from benchloop.colab.runners import (  # noqa: E402
    artifact_status,
    default_answers_per_task,
    plan_scorer_shard,
    run_scorer_shard,
)


def _ids(count: int = ONLINE_MIND2WEB_TASK_COUNT) -> list[str]:
    return [f"online_task_{index:03d}" for index in range(count)]


def _write_manifest(path: Path, ids: list[str]) -> Path:
    path.write_text(json.dumps({"task_ids": ids}), encoding="utf-8")
    return path


def _online_result(task_id: str, reference_length: int = 7) -> dict:
    return {
        "schema_version": "online-mind2web-v2",
        "task": "Find the example page.",
        "task_id": task_id,
        "agent_final_answer": "Done.",
        "reference_length": reference_length,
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
    run_dir: Path,
    task_id: str,
    *,
    reference_length: int = 7,
    document: dict | None = None,
) -> Path:
    task_dir = run_dir / "trajectories" / task_id
    trajectory = task_dir / "trajectory"
    trajectory.mkdir(parents=True, exist_ok=True)
    for name in ("0000.png", "0001.png"):
        (trajectory / name).write_bytes(b"png")
    payload = document if document is not None else _online_result(task_id, reference_length)
    (task_dir / "result.json").write_text(json.dumps(payload), encoding="utf-8")
    return task_dir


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
    subprocess.run(
        ["git", "-C", str(path), "add", "README.md"],
        check=True,
        capture_output=True,
        text=True,
    )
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


def _write_raw_records(path: Path, task_ids: list[str], *, successes: set[str] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for task_id in task_ids:
        label = 1 if successes is not None and task_id in successes else 0
        lines.append(
            json.dumps(
                {
                    "task_id": task_id,
                    "predicted_label": label,
                    "evaluation_details": {"predicted_label": label, "response": "ok"},
                }
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _make_online_store(
    run_dir: Path,
    *,
    benchmark_commit: str,
    revision: str | None = "rev-test-123",
    agent_name: str = "agent",
    judge_model: str = "gpt-6-luna",
    audit_passed: bool = True,
) -> RunStore:
    pin = suite_pin("online-mind2web")
    store = RunStore(run_dir)
    store.create_run(
        run_id="online-official-pilot",
        suite="online-mind2web",
        track="official_candidate",
        code={
            "benchmark_commit": benchmark_commit,
            "upstream_repo": pin["repo"],
            "upstream_commit": pin["commit"],
        },
        dataset={
            "hf_repo": pin["dataset"],
            "revision": revision,
            "revision_must_be_resolved": revision is None,
            "revision_source": "test" if revision else "unresolved",
        },
        runtime={"provider": "test"},
        agent={"name": agent_name, "answers_per_task": 1},
        judge={"mode": "official_api", "model": judge_model},
    )
    store.update_manifest(
        audit_passed=audit_passed,
        official_candidate=True,
        official=False,
        promoted=False,
        eval_reference_date="2026-12-21",
    )
    return store


def _build_run(
    base: Path,
    *,
    revision: str | None = "rev-test-123",
    artifacts_for: list[str] | None = None,
    reference_length: int = 7,
    create_artifacts: bool = False,
) -> dict:
    repo = base / "benchmark_repo"
    head = _clean_git_repo(repo)
    run_dir = base / "run"
    ids = _ids()
    store = _make_online_store(run_dir, benchmark_commit=head, revision=revision)
    source = _write_manifest(base / "task_ids_source.json", ids)
    prepare_online_official_task_manifest(source, run_dir)
    upstream = base / "Online-Mind2Web"
    (upstream / "src").mkdir(parents=True, exist_ok=True)
    (upstream / "src" / "run.py").write_text("print('stub')\n", encoding="utf-8")
    manifest = store.load_manifest()
    code = dict(manifest.get("code") or {})
    code["upstream_pin_evidence"] = {
        "repo": suite_pin("online-mind2web")["repo"],
        "commit": suite_pin("online-mind2web")["commit"],
        "dataset": suite_pin("online-mind2web")["dataset"],
        "dataset_revision": revision,
        "checkout": str(upstream),
    }
    store.update_manifest(code=code)
    ref_lengths = {task_id: reference_length for task_id in ids}
    if create_artifacts:
        artifacts_for = list(ids)
    for task_id in artifacts_for or []:
        _write_online_artifact(run_dir, task_id, reference_length=reference_length)
    return {
        "repo": repo,
        "head": head,
        "run_dir": run_dir,
        "store": store,
        "ids": ids,
        "source": source,
        "upstream": upstream,
        "reference_lengths": ref_lengths,
        "reference_length": reference_length,
    }


def _pin_ok():
    pin = suite_pin("online-mind2web")
    return mock.patch(
        "benchloop.colab.online_official.verify_upstream_pin",
        return_value={
            "ok": True,
            "verified": True,
            "clean": True,
            "head": pin["commit"],
            "expected_commit": pin["commit"],
            "reason": "test pin ok",
        },
    )


def _repo_clean(head: str):
    return mock.patch(
        "benchloop.colab.online_official.benchmark_repo_state",
        return_value={
            "checked": True,
            "clean": True,
            "head": head,
            "reason": "clean",
            "porcelain": [],
        },
    )


class OnlineScorerPortability(unittest.TestCase):
    def test_contract_and_linux_override_windows_default(self):
        entry = scorer.scorer_entry("online-mind2web")
        self.assertEqual(entry["status"], "blocked_gated")
        self.assertEqual(entry["prerequisite_gate"], "online_mind2web_official_v1")
        self.assertEqual(entry["cwd"], "C:\\Users\\HP\\bench\\Online-Mind2Web")
        self.assertEqual(entry["cwd_posix"], "/content/work/Online-Mind2Web")
        for key in ("command", "command_posix"):
            for flag in (
                "--mode",
                "--model",
                "--trajectories_dir",
                "--api_key",
                "--output_path",
                "--score_threshold",
                "--num_worker",
            ):
                self.assertIn(flag, entry[key])
        self.assertEqual(entry["defaults"]["judge_model"], "gpt-6-luna")
        self.assertEqual(entry["defaults"]["num_worker"], "1")

        def assert_required(argv: list[str]) -> None:
            self.assertEqual(
                argv[argv.index("--mode") + 1], "WebJudge_Online_Mind2Web_eval"
            )
            self.assertEqual(argv[argv.index("--model") + 1], "gpt-6-luna")
            self.assertEqual(argv[argv.index("--score_threshold") + 1], "3")
            self.assertIn("--num_worker", argv)
            self.assertIn("--trajectories_dir", argv)
            self.assertIn("--output_path", argv)
            self.assertEqual(argv[argv.index("--api_key") + 1], "test-key")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Online-Mind2Web"
            (root / ".venv" / "bin").mkdir(parents=True)
            (root / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
            with mock.patch("benchloop.scorer.os.name", "nt"):
                default_cmd = scorer.render_scorer_command(
                    "online-mind2web",
                    agent_name="a",
                    task_id="t",
                    context={"api_key": "test-key"},
                    env={},
                )
                self.assertTrue(default_cmd[0].endswith("python.exe"))
                self.assertIn("Online-Mind2Web", default_cmd[0])
                assert_required(default_cmd)
                self.assertEqual(
                    scorer.resolve_scorer_cwd("online-mind2web", env={}), entry["cwd"]
                )
            env = {"BENCHLOOP_ONLINE_MIND2WEB_ROOT": str(root)}
            override = scorer.render_scorer_command(
                "online-mind2web",
                agent_name="a",
                task_id="t",
                context={"api_key": "test-key"},
                env=env,
            )
            self.assertEqual(override[0], str(root / ".venv" / "bin" / "python"))
            self.assertEqual(override[1], "src/run.py")
            assert_required(override)
            self.assertEqual(scorer.resolve_scorer_cwd("online-mind2web", env=env), str(root))
            self.assertEqual(
                override[override.index("--trajectories_dir") + 1], "data/trajectories"
            )
            self.assertEqual(
                override[override.index("--output_path") + 1], "data/eval_results"
            )
            self.assertFalse(any("C:\\Users\\HP\\bench" in part for part in override))

            explicit = scorer.render_scorer_command(
                "online-mind2web",
                agent_name="a",
                task_id="t",
                context={"api_key": "test-key"},
                env={
                    "BENCHLOOP_ONLINE_MIND2WEB_ROOT": str(root),
                    "BENCHLOOP_ONLINE_MIND2WEB_PYTHON": "/usr/bin/python3.11",
                },
            )
            self.assertEqual(explicit[0], "/usr/bin/python3.11")
            assert_required(explicit)

            no_venv = Path(tmp) / "plain"
            no_venv.mkdir()
            plain = scorer.render_scorer_command(
                "online-mind2web",
                agent_name="a",
                task_id="t",
                context={"api_key": "test-key"},
                env={"BENCHLOOP_ONLINE_MIND2WEB_ROOT": str(no_venv)},
            )
            self.assertEqual(plain[0], "python")
            assert_required(plain)
            with mock.patch("benchloop.scorer.os.name", "posix"):
                posix = scorer.render_scorer_command(
                    "online-mind2web",
                    agent_name="a",
                    task_id="t",
                    context={"api_key": "test-key"},
                    env={},
                )
                self.assertEqual(posix[0], "python")
                assert_required(posix)
                self.assertEqual(
                    scorer.resolve_scorer_cwd("online-mind2web", env={}),
                    "/content/work/Online-Mind2Web",
                )

    def test_required_args_passed_to_subprocess(self):
        captured = {}

        def fake_run(argv, **kwargs):
            captured["argv"] = argv
            captured.update(kwargs)
            return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")

        context = {
            "prerequisites": {"passed": True, "reason": "test"},
            "trajectories_dir": "/run/scorer/shard/output/trajectories",
            "output_path": "/run/scorer/shard/output/results",
            "judge_model": "gpt-6-luna",
            "num_worker": "1",
            "shard_id": "shard-test",
        }
        with mock.patch("benchloop.scorer.subprocess.run", side_effect=fake_run):
            result = scorer.run_official_scorer(
                "online-mind2web",
                agent_name="agent",
                task_id="shard-test",
                cwd="/root/Online-Mind2Web",
                env={
                    "OPENAI_API_KEY": "sk-test-value",
                    "BENCHLOOP_ONLINE_MIND2WEB_ROOT": "/root/Online-Mind2Web",
                },
                context=context,
                timeout=5,
            )
        self.assertTrue(result["ok"])
        argv = captured["argv"]
        self.assertEqual(argv[0], "python")
        self.assertEqual(argv[1], "src/run.py")
        self.assertEqual(argv[argv.index("--mode") + 1], "WebJudge_Online_Mind2Web_eval")
        self.assertEqual(argv[argv.index("--model") + 1], "gpt-6-luna")
        self.assertEqual(argv[argv.index("--trajectories_dir") + 1], context["trajectories_dir"])
        self.assertEqual(argv[argv.index("--output_path") + 1], context["output_path"])
        self.assertEqual(argv[argv.index("--score_threshold") + 1], "3")
        self.assertEqual(argv[argv.index("--num_worker") + 1], "1")
        self.assertEqual(argv[argv.index("--api_key") + 1], "sk-test-value")
        self.assertEqual(captured["cwd"], "/root/Online-Mind2Web")
        self.assertFalse(captured.get("shell", False))

    def test_blocked_gated_fails_closed_and_launch_timeout_caught(self):
        with mock.patch("benchloop.scorer.subprocess.run", side_effect=AssertionError("must not run")):
            blocked = scorer.run_official_scorer(
                "online-mind2web",
                agent_name="a",
                task_id="shard-x",
                env={"OPENAI_API_KEY": "sk-test"},
                context={},
            )
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["blocked"], "blocked_gated")
        self.assertFalse(blocked["gate"]["passed"])

        prereq = {"prerequisites": {"passed": True, "reason": "test"}}
        with mock.patch(
            "benchloop.scorer.subprocess.run",
            side_effect=FileNotFoundError("missing online python"),
        ):
            launch = scorer.run_official_scorer(
                "online-mind2web",
                agent_name="a",
                task_id="shard-x",
                env={"OPENAI_API_KEY": "sk-test"},
                context=prereq,
                timeout=5,
            )
        self.assertFalse(launch["ok"])
        self.assertEqual(launch["blocked"], "launch_error")
        self.assertIn("FileNotFoundError", launch["reason"])

        with mock.patch(
            "benchloop.scorer.subprocess.run",
            side_effect=subprocess.TimeoutExpired(["python"], 5),
        ):
            timeout = scorer.run_official_scorer(
                "online-mind2web",
                agent_name="a",
                task_id="shard-x",
                env={"OPENAI_API_KEY": "sk-test"},
                context=prereq,
                timeout=5,
            )
        self.assertFalse(timeout["ok"])
        self.assertEqual(timeout["blocked"], "timeout")

    def test_clean_egress_readiness_is_explicit_and_never_probes(self):
        missing = online_clean_egress_readiness(env={})
        self.assertFalse(missing["clean_egress_ok"])
        self.assertEqual(missing["source"], "missing")
        self.assertFalse(missing["network_probe_performed"])
        env = {"BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1"}
        ok = online_clean_egress_readiness(env=env)
        self.assertTrue(ok["clean_egress_ok"])
        self.assertEqual(ok["source"], "env")
        explicit = online_clean_egress_readiness(env={}, explicit=True)
        self.assertTrue(explicit["clean_egress_ok"])
        self.assertEqual(explicit["source"], "explicit")
        preflight = collect_preflight(env=env, workdir=ROOT)
        self.assertTrue(preflight["online_mind2web_readiness"]["clean_egress_ok"])
        self.assertFalse(preflight["online_mind2web_readiness"]["network_probe_performed"])

    def test_suite_specific_answers_per_task_defaults(self):
        self.assertEqual(default_answers_per_task("mind2web2"), 3)
        self.assertEqual(default_answers_per_task("online-mind2web"), 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_id = "online_task_000"
            _write_online_artifact(root, task_id)
            status = artifact_status(
                "online-mind2web",
                task_id,
                artifacts_root=root,
                agent_name="agent",
            )
            self.assertTrue(status["ready"])
            self.assertEqual(
                status["validation"]["screenshot_count"], 2
            )
            answer_dir = root / "answers" / "agent" / task_id
            answer_dir.mkdir(parents=True)
            for index in range(1, 4):
                (answer_dir / f"answer_{index}.md").write_text("answer", encoding="utf-8")
            mind = artifact_status(
                "mind2web2",
                task_id,
                artifacts_root=root,
                agent_name="agent",
            )
            self.assertTrue(mind["ready"])
            self.assertEqual(mind["validation"]["answers_per_task"], 3)


class OnlineManifestShardsReferenceLengths(unittest.TestCase):
    def test_300_task_and_6_shard_plan(self):
        ids = _ids()
        info = normalize_online_task_ids(ids)
        self.assertEqual(info["coverage"], "full_300")
        self.assertEqual(info["task_count"], ONLINE_MIND2WEB_TASK_COUNT)
        with self.assertRaises(ValueError):
            normalize_online_task_ids(ids[:-1])
        with self.assertRaises(ValueError):
            normalize_online_task_ids(ids + [ids[0]])
        with self.assertRaises(ValueError):
            normalize_online_task_ids(ids[:-1] + ["../escape"])
        with self.assertRaises(ValueError):
            normalize_online_task_ids(ids, coverage="private_120")
        plan = build_online_shard_plan(ids)
        self.assertEqual(plan["shard_count"], ONLINE_MIND2WEB_SHARD_COUNT)
        self.assertEqual(plan["shard_size"], ONLINE_MIND2WEB_SHARD_SIZE)
        self.assertEqual(len(plan["shards"]), 6)
        self.assertTrue(all(row["task_count"] == 50 for row in plan["shards"]))
        self.assertEqual(sum(len(row["task_ids"]) for row in plan["shards"]), 300)
        self.assertEqual(validate_online_shard_plan(plan, ids), [])
        broken = [dict(row) for row in plan["shards"]]
        broken[0] = {**broken[0], "task_ids": broken[0]["task_ids"] + [broken[1]["task_ids"][0]]}
        self.assertTrue(validate_online_shard_plan(broken, ids))
        self.assertTrue(validate_online_shard_plan(plan["shards"][:5], ids))
        short = [dict(row) for row in plan["shards"]]
        short[0] = {**short[0], "task_ids": short[0]["task_ids"][:-1]}
        self.assertTrue(validate_online_shard_plan(short, ids))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = _write_manifest(root / "supplied.json", ids)
            prepared = prepare_online_official_task_manifest(source, root / "run")
            self.assertEqual(prepared["task_count"], 300)
            self.assertTrue((root / "run" / "task_ids.json").is_file())
            self.assertTrue((root / "run" / "shard_plan.json").is_file())
            loaded = load_run_online_official_task_manifest(root / "run")
            self.assertEqual(loaded["task_ids"], ids)
            self.assertEqual(len(loaded["shard_plan"]["shards"]), 6)
            with self.assertRaises(ValueError):
                load_online_official_task_manifest(_write_manifest(root / "bad.json", ids[:10]))

    def test_reference_length_loading_and_validator_behavior(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping = {"task_a": 4, "task_b": 6}
            path = root / "mapping.json"
            path.write_text(json.dumps(mapping), encoding="utf-8")
            self.assertEqual(load_online_reference_lengths(path), mapping)
            rows = root / "rows.json"
            rows.write_text(
                json.dumps(
                    {
                        "tasks": [
                            {"task_id": "task_a", "reference_length": 4},
                            {"id": "task_b", "expected_reference_length": "6"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(load_online_reference_lengths(rows), mapping)
            jsonl = root / "rows.jsonl"
            jsonl.write_text(
                '{"task_id":"task_a","reference_length":4}\n'
                '{"task_id":"task_b","reference_length":6}\n',
                encoding="utf-8",
            )
            self.assertEqual(load_online_reference_lengths(jsonl), mapping)
            approx = root / "matches.json"
            approx.write_text(
                json.dumps(
                    {
                        "matches": [
                            {"task_id": "task_a", "source_reference_length": 4}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_online_reference_lengths(approx)
            bad = root / "bad.json"
            bad.write_text(json.dumps({"task_a": 0}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_online_reference_lengths(bad)
            env = {"BENCHLOOP_ONLINE_REFERENCE_LENGTHS": str(path)}
            self.assertEqual(resolve_online_reference_lengths(env=env), mapping)
            self.assertEqual(
                resolve_online_reference_lengths(
                    env={}, explicit={"task_c": 9}
                ),
                {"task_c": 9},
            )
            self.assertEqual(
                resolve_online_reference_lengths(
                    env={}, manifest={"expected_reference_lengths": mapping}
                ),
                mapping,
            )
            self.assertEqual(resolve_online_reference_lengths(env={}), {})

        # Validator behavior when expected map is absent stays permissive
        # (except reference_length == agent step count); with expected map it fails.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_dir = _write_online_artifact(root, "task_a", reference_length=7)
            from benchloop.colab.online_schema import validate_online_mind2web_artifact

            ok = validate_online_mind2web_artifact("task_a", task_dir / "result.json")
            self.assertTrue(ok["valid"], ok["errors"])
            mismatch = validate_online_mind2web_artifact(
                "task_a", task_dir / "result.json", expected_reference_length=12
            )
            self.assertFalse(mismatch["valid"])
            self.assertTrue(any("reference_length" in err for err in mismatch["errors"]))

    def test_gate_marks_reference_lengths_incomplete_when_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base, artifacts_for=[])
            env = {
                "OPENAI_API_KEY": "sk-test",
                "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1",
            }
            with _pin_ok():
                gate = check_online_mind2web_official_prerequisites(
                    fixture["store"],
                    task_ids=fixture["ids"][:2],
                    agent_name="agent",
                    env=env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths={},
                    require_reference_lengths=True,
                    require_clean_egress=True,
                    require_benchmark_clean=True,
                )
            self.assertFalse(gate["passed"])
            self.assertFalse(gate["reference_lengths_complete"])
            self.assertIn("reference lengths", gate["reason"])
            self.assertFalse(gate["checks"]["reference_lengths"]["provided"])

    def test_raw_output_parsing_and_aggregation_enforce_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = ["task_a", "task_b", "task_c"]
            raw = _write_raw_records(
                root / "out" / online_webjudge_output_filename(),
                ids,
                successes={"task_a", "task_c"},
            )
            parsed = parse_online_mind2web_webjudge_output(
                root / "out", expected_task_ids=ids
            )
            self.assertEqual(parsed["task_count"], 3)
            self.assertEqual(parsed["success_count"], 2)
            self.assertEqual(parsed["metrics"]["average_sr"], round(200.0 / 3.0, 6))
            self.assertEqual(parsed["predicted_labels"], {"task_a": 1, "task_b": 0, "task_c": 1})
            self.assertEqual(parsed["output_sha256"], hashlib.sha256(raw.read_bytes()).hexdigest())

            list_file = root / "list.json"
            list_file.write_text(
                json.dumps(
                    [
                        {"task_id": tid, "predicted_label": 1}
                        for tid in ids
                    ]
                ),
                encoding="utf-8",
            )
            parsed_list = parse_online_mind2web_webjudge_output(
                list_file, expected_task_ids=ids
            )
            self.assertEqual(parsed_list["metrics"]["average_sr"], 100.0)

            for name, content in (
                ("subset", "\n".join(json.dumps({"task_id": tid, "predicted_label": 1}) for tid in ids[:2])),
                (
                    "duplicate",
                    "\n".join(
                        json.dumps({"task_id": tid, "predicted_label": 1})
                        for tid in [ids[0], ids[0], ids[1], ids[2]]
                    ),
                ),
                (
                    "extra",
                    "\n".join(
                        json.dumps({"task_id": tid, "predicted_label": 1})
                        for tid in [*ids, "unexpected"]
                    ),
                ),
                (
                    "bad_label",
                    "\n".join(
                        [
                            json.dumps({"task_id": ids[0], "predicted_label": 2}),
                            json.dumps({"task_id": ids[1], "predicted_label": 0}),
                            json.dumps({"task_id": ids[2], "predicted_label": 1}),
                        ]
                    ),
                ),
                ("empty", ""),
            ):
                with self.subTest(name=name):
                    bad = root / f"{name}.jsonl"
                    bad.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        parse_online_mind2web_webjudge_output(
                            bad, expected_task_ids=ids
                        )

            shard_a = _write_raw_records(
                root / "shard_a" / online_webjudge_output_filename(),
                ["task_a", "task_b"],
                successes={"task_a"},
            )
            shard_b = _write_raw_records(
                root / "shard_b" / online_webjudge_output_filename(),
                ["task_c"],
                successes={"task_c"},
            )
            combined = root / "combined.jsonl"
            aggregated = aggregate_online_mind2web_webjudge_outputs(
                [shard_a, shard_b],
                expected_task_ids=ids,
                destination=combined,
            )
            self.assertTrue(combined.is_file())
            self.assertEqual(aggregated["metrics"]["average_sr"], round(200.0 / 3.0, 6))
            self.assertEqual(len(aggregated["source_outputs"]), 2)
            with self.assertRaises(ValueError):
                aggregate_online_mind2web_webjudge_outputs(
                    [shard_a], expected_task_ids=ids
                )
            with self.assertRaises(ValueError):
                aggregate_online_mind2web_webjudge_outputs(
                    [shard_a, shard_b],
                    expected_task_ids=[*ids, "task_d"],
                )


class OnlineRunnerAndRollout(unittest.TestCase):
    def test_runner_plan_uses_run_paths_and_one_shard_invocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            first_ids = _ids(3)
            fixture = _build_run(base, artifacts_for=first_ids)
            env = {"BENCHLOOP_ONLINE_MIND2WEB_ROOT": str(fixture["upstream"])}
            plan = plan_scorer_shard(
                fixture["store"],
                suite="online-mind2web",
                task_ids=fixture["ids"][:3],
                artifacts_root=fixture["run_dir"],
                agent_name="agent",
                shard_size=3,
                expected_reference_lengths=fixture["reference_lengths"],
                env=env,
            )
            self.assertEqual(len(plan), 3)
            self.assertEqual(plan[0]["scope"], "online_shard_whole_directory")
            command = plan[0]["command"]
            self.assertIn("--mode", command)
            self.assertEqual(command[command.index("--api_key") + 1], "<redacted>")
            trajectories_dir = command[command.index("--trajectories_dir") + 1]
            output_path = command[command.index("--output_path") + 1]
            self.assertIn(str(fixture["run_dir"] / "scorer" / "online_webjudge"), trajectories_dir)
            self.assertIn(str(fixture["run_dir"] / "scorer" / "online_webjudge"), output_path)
            self.assertNotIn("C:\\Users\\HP\\bench", " ".join(command))
            self.assertEqual(first_ids, fixture["ids"][:3])

    def test_runner_invokes_scorer_once_per_shard_and_parses_raw_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ids = _ids(300)
            fixture = _build_run(base, artifacts_for=ids[:3])
            env = {
                "OPENAI_API_KEY": "sk-supersecretvalue123",
                "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1",
            }
            calls = []

            def fake_scorer(suite, *, agent_name, task_id, cwd=None, env=None, context=None, timeout=0):
                calls.append(
                    {
                        "suite": suite,
                        "agent_name": agent_name,
                        "task_id": task_id,
                        "cwd": cwd,
                        "env": env,
                        "context": context,
                        "timeout": timeout,
                    }
                )
                trajectories = Path(context["trajectories_dir"])
                staged = sorted(
                    path.name for path in trajectories.iterdir() if path.is_dir()
                )
                output_dir = Path(context["output_path"])
                output_dir.mkdir(parents=True, exist_ok=True)
                raw_path = output_dir / online_webjudge_output_filename(
                    model=context["judge_model"]
                )
                lines = [
                    json.dumps(
                        {
                            "task_id": tid,
                            "predicted_label": 1 if tid != ids[1] else 0,
                        }
                    )
                    for tid in staged
                ]
                raw_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                return {
                    "suite": "online-mind2web",
                    "argv": ["python", "src/run.py", "--api_key", "sk-supersecretvalue123"],
                    "ok": True,
                    "blocked": None,
                    "reason": None,
                    "returncode": 0,
                    "stdout": "",
                    "stderr": "",
                }

            with _pin_ok(), _repo_clean(fixture["head"]), mock.patch(
                "benchloop.colab.runners.run_official_scorer", side_effect=fake_scorer
            ):
                result = run_scorer_shard(
                    fixture["store"],
                    suite="online-mind2web",
                    task_ids=ids[:3],
                    artifacts_root=fixture["run_dir"],
                    agent_name="agent",
                    shard_size=3,
                    execute=True,
                    env=env,
                    expected_reference_lengths=fixture["reference_lengths"],
                )
            self.assertTrue(result["executed"])
            self.assertEqual(result["scorer_invocations"], 1)
            self.assertEqual(len(calls), 1)
            self.assertEqual(
                sorted(calls[0]["context"]["trajectories_dir"].split(os.sep)[-1:]), ["trajectories"]
            )
            self.assertTrue(result["official"] is False)
            self.assertIsNone(result["official_score"])
            self.assertEqual(result["raw_output"]["task_count"], 3)
            self.assertAlmostEqual(result["raw_output"]["metrics"]["average_sr"], 66.666667, places=5)
            statuses = {row["task_id"]: row for row in result["results"]}
            self.assertEqual(statuses[ids[0]]["status"], "scored")
            self.assertEqual(statuses[ids[0]]["score"], 1.0)
            self.assertEqual(statuses[ids[1]]["score"], 0.0)
            tasks = fixture["store"].read_tasks()
            self.assertEqual(len(tasks), 3)
            self.assertTrue(all(row["status"] == "scored" for row in tasks))
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])
            invocation_files = list(
                (fixture["run_dir"] / "scorer" / "online_webjudge").rglob(
                    "scorer_invocation.json"
                )
            )
            self.assertEqual(len(invocation_files), 1)
            self.assertNotIn(
                "sk-supersecretvalue123",
                invocation_files[0].read_text(encoding="utf-8"),
            )

    def test_runner_blocks_gated_without_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base, artifacts_for=["online_task_000"])
            with _pin_ok(), _repo_clean(fixture["head"]), mock.patch(
                "benchloop.colab.runners.run_official_scorer",
                side_effect=AssertionError("gated scorer must not run"),
            ):
                result = run_scorer_shard(
                    fixture["store"],
                    suite="online-mind2web",
                    task_ids=["online_task_000"],
                    artifacts_root=fixture["run_dir"],
                    agent_name="agent",
                    shard_size=1,
                    execute=True,
                    env={"OPENAI_API_KEY": "sk-test"},
                    expected_reference_lengths=fixture["reference_lengths"],
                )
            self.assertFalse(result["executed"])
            self.assertEqual(result["blocked"], "blocked_gated")
            self.assertFalse(result["gate"]["passed"])
            self.assertEqual(result["results"][0]["status"], "blocked")
            row = fixture["store"].read_tasks()[-1]
            self.assertEqual(row["status"], "blocked")
            self.assertIsNone(row["score"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])

    def test_rollout_bridge_fails_closed_and_validates_fake_agent_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base)
            run_dir = fixture["run_dir"]
            task_id = fixture["ids"][0]
            missing = run_online_mind2web_rollout(
                run_dir,
                agent_name="agent",
                task_ids=[task_id],
                env={},
                execute=True,
                expected_reference_lengths=fixture["reference_lengths"],
            )
            self.assertFalse(missing["executed"])
            self.assertEqual(missing["blocked"], "missing_agent_command")
            self.assertFalse((run_dir / "trajectories").exists())

            script = base / "fake_online_agent.py"
            argv_log = base / "argv_log.json"
            context_log = base / "context_log.json"
            script.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                f"Path({str(argv_log)!r}).write_text(json.dumps(sys.argv), encoding='utf-8')\n"
                "context = json.loads(sys.stdin.read())\n"
                f"Path({str(context_log)!r}).write_text(json.dumps(context), encoding='utf-8')\n"
                "result_path = Path(context['result_path'])\n"
                "trajectory = Path(context['trajectory_dir'])\n"
                "trajectory.mkdir(parents=True, exist_ok=True)\n"
                "(trajectory / '0000.png').write_bytes(b'png0')\n"
                "(trajectory / '0001.png').write_bytes(b'png1')\n"
                "document = {\n"
                "  'schema_version': 'online-mind2web-v2',\n"
                "  'task': 'Find the example page.',\n"
                "  'task_id': context['task_id'],\n"
                "  'agent_final_answer': 'Done.',\n"
                "  'reference_length': context['expected_reference_length'] or 7,\n"
                "  'action_history': [\n"
                "    {'step': 0, 'screenshot': '0000.png', 'url': 'https://example.com/',\n"
                "     'action': 'page -> NAVIGATE -> initial navigation | SUCCESS',\n"
                "     'action_status': 'SUCCESS', 'thought': 'Navigate.'},\n"
                "    {'step': 1, 'screenshot': '0001.png', 'url': 'https://example.com/result',\n"
                "     'action': 'TASK_COMPLETE -> ANSWER: Done.',\n"
                "     'action_status': None, 'thought': None},\n"
                "  ],\n"
                "}\n"
                "result_path.write_text(json.dumps(document), encoding='utf-8')\n",
                encoding="utf-8",
            )
            command = [sys.executable, str(script)]
            secret = "sk-rolloutsecret12345"
            not_ready = run_online_mind2web_rollout(
                run_dir,
                agent_name="agent",
                task_ids=[task_id],
                command=command,
                env={"OPENAI_API_KEY": secret},
                execute=True,
                expected_reference_lengths=fixture["reference_lengths"],
                task_metadata={
                    task_id: {
                        "instruction": "Complete a Dillard's checkout payment",
                        "task": "SECRET_PROMPT_TEXT",
                    }
                },
            )
            self.assertFalse(not_ready["executed"])
            self.assertEqual(not_ready["blocked"], "clean_egress_not_ready")
            self.assertFalse(argv_log.exists())

            ok = run_online_mind2web_rollout(
                run_dir,
                agent_name="agent",
                task_ids=[task_id],
                command=command,
                env={
                    "OPENAI_API_KEY": secret,
                    "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1",
                },
                execute=True,
                expected_reference_lengths=fixture["reference_lengths"],
                task_metadata={
                    task_id: {
                        "instruction": "Complete a Dillard's checkout payment",
                        "task": "SECRET_PROMPT_TEXT",
                    }
                },
            )
            self.assertTrue(ok["executed"], ok)
            self.assertTrue(ok["ok"], ok)
            self.assertEqual(ok["tasks_ok"], 1)
            result_path = run_dir / "trajectories" / task_id / "result.json"
            self.assertTrue(result_path.is_file())
            self.assertTrue((run_dir / "trajectories" / task_id / "trajectory" / "0000.png").is_file())
            self.assertTrue((run_dir / "trajectories" / task_id / "trajectory" / "0001.png").is_file())
            logged_argv = json.loads(argv_log.read_text(encoding="utf-8"))
            self.assertEqual(logged_argv, [str(script)])
            self.assertNotIn(task_id, " ".join(logged_argv))
            self.assertNotIn("SECRET_PROMPT_TEXT", " ".join(logged_argv))
            context = json.loads(context_log.read_text(encoding="utf-8"))
            self.assertEqual(context["task_id"], task_id)
            self.assertTrue(context["write_interception"]["enabled"])
            self.assertIn("init_script", context["write_interception"])
            self.assertEqual(context["expected_reference_length"], 7)
            self.assertNotIn(secret, json.dumps(ok))
            self.assertNotIn(secret, result_path.read_text(encoding="utf-8"))

            # Missing result / invalid result / launch errors fail closed.
            empty_script = base / "empty_online_agent.py"
            empty_script.write_text("pass\n", encoding="utf-8")
            no_result = run_online_rollout_task(
                task_id="task_missing_result",
                run_dir=run_dir,
                command=[sys.executable, str(empty_script)],
                env={},
                timeout_s=10,
                expected_reference_length=7,
            )
            self.assertEqual(no_result["status"], "error")
            self.assertEqual(no_result["blocked"], "missing_result_json")
            bad_script = base / "bad_online_agent.py"
            bad_script.write_text(
                "import json\n"
                "from pathlib import Path\n"
                "context = json.loads(__import__('sys').stdin.read())\n"
                "result = Path(context['result_path'])\n"
                "Path(context['trajectory_dir']).mkdir(parents=True, exist_ok=True)\n"
                "(Path(context['trajectory_dir']) / '0000.png').write_bytes(b'png')\n"
                "doc = {'schema_version': 'online-mind2web-v2', 'task': 'x',\n"
                " 'task_id': context['task_id'], 'reference_length': 7,\n"
                " 'action_history': [{'step': 0, 'screenshot': '0000.png',\n"
                " 'url': 'https://example.com', 'action': 'TASK_COMPLETE -> ANSWER: x'}]}\n"
                "result.write_text(json.dumps(doc), encoding='utf-8')\n",
                encoding="utf-8",
            )
            invalid = run_online_rollout_task(
                task_id="task_invalid_result",
                run_dir=run_dir,
                command=[sys.executable, str(bad_script)],
                env={},
                timeout_s=10,
                expected_reference_length=7,
            )
            self.assertEqual(invalid["status"], "error")
            self.assertEqual(invalid["blocked"], "invalid_result")
            launch = run_online_rollout_task(
                task_id="task_launch_error",
                run_dir=run_dir,
                command=[str(base / "does-not-exist.exe")],
                env={},
                timeout_s=5,
                expected_reference_length=7,
            )
            self.assertEqual(launch["status"], "blocked")
            self.assertEqual(launch["blocked"], "launch_error")

    def test_install_write_interception_helper_on_browser_context(self):
        import types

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
        installed = install_online_write_interception(
            context,
            task_id="dillards-1",
            task="Complete Dillard's checkout payment",
        )
        self.assertTrue(installed["installed"])
        self.assertTrue(installed["route_installed"])
        self.assertTrue(installed["init_script_installed"])
        handler = context.routes[0][1]
        blocked = FakeRoute("POST", "https://www.dillards.com/checkout/payment")
        handler(blocked)
        self.assertTrue(blocked.aborted)
        get_route = FakeRoute("GET", "https://www.dillards.com/")
        handler(get_route)
        self.assertTrue(get_route.continued)

    def test_bootstrap_online_revision_resolution_and_guardrails(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            result = bootstrap(
                "online-mind2web",
                run_id="online-unresolved",
                work_root=base / "work",
                drive_root=base / "drive",
                execute=False,
                env={"MIND2WEB2_EVAL_DATE": "2026-01-02"},
            )
            manifest = result["manifest"]
            self.assertIsNone(manifest["dataset"]["revision"])
            self.assertTrue(manifest["dataset"]["revision_must_be_resolved"])
            self.assertTrue(manifest["revision_must_be_resolved"])
            self.assertFalse(manifest["official"])
            self.assertFalse(manifest["promoted"])
            self.assertFalse(manifest["official_loop_r"]["promoted"])
            self.assertTrue(manifest["official_loop_r"]["blocked"])
            self.assertTrue(manifest["official_loop_r_blocked"])
            self.assertTrue(any("revision" in gap for gap in manifest["unresolved_gaps"]))
            self.assertEqual(manifest["agent"]["answers_per_task"], 1)
            with self.assertRaises(BootstrapBlockedError):
                bootstrap(
                    "online-mind2web",
                    run_id="online-unresolved",
                    work_root=base / "work",
                    drive_root=base / "drive",
                    execute=True,
                    env={"MIND2WEB2_EVAL_DATE": "2026-01-02"},
                )
            blocked_manifest = RunStore(base / "drive" / "online-unresolved").load_manifest()
            self.assertFalse(blocked_manifest["official"])
            self.assertFalse(blocked_manifest["official_loop_r"]["promoted"])
            self.assertTrue(blocked_manifest["official_loop_r"]["blocked"])

            resolved = bootstrap(
                "online-mind2web",
                run_id="online-env-rev",
                work_root=base / "work",
                drive_root=base / "drive",
                execute=False,
                env={
                    "MIND2WEB2_EVAL_DATE": "2026-01-02",
                    "BENCHLOOP_ONLINE_MIND2WEB_REVISION": "rev-from-env",
                },
            )["manifest"]
            self.assertEqual(resolved["dataset"]["revision"], "rev-from-env")
            self.assertFalse(resolved["dataset"]["revision_must_be_resolved"])
            self.assertEqual(resolved["dataset"]["revision_source"], "env")
            self.assertFalse(resolved["official"])
            self.assertFalse(resolved["promoted"])
            self.assertFalse(resolved["official_loop_r"]["promoted"])
            self.assertFalse(resolved["official_loop_r"]["blocked"])
            self.assertFalse(resolved["official_loop_r_blocked"])

            explicit = bootstrap(
                "online-mind2web",
                run_id="online-explicit-rev",
                work_root=base / "work",
                drive_root=base / "drive",
                execute=False,
                env={
                    "MIND2WEB2_EVAL_DATE": "2026-01-02",
                    "BENCHLOOP_ONLINE_MIND2WEB_REVISION": "rev-from-env",
                },
                dataset_revision="rev-explicit",
            )["manifest"]
            self.assertEqual(explicit["dataset"]["revision"], "rev-explicit")
            self.assertEqual(explicit["dataset"]["revision_source"], "explicit")
            self.assertEqual(
                resolve_dataset_revision("mind2web2", env={})["revision"],
                suite_pin("mind2web2")["dataset_revision"],
            )


class OnlineFinalizeAndSubmission(unittest.TestCase):
    def test_finalize_dry_run_then_records_only_with_full_valid_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base, create_artifacts=True)
            ids = fixture["ids"]
            # Split raw WebJudge output across two shard directories.
            raw_dir = fixture["run_dir"] / "scorer" / "online_webjudge"
            filename = online_webjudge_output_filename()
            _write_raw_records(
                raw_dir / "shard-a" / "output" / filename,
                ids[:150],
                successes=set(ids[:150]),
            )
            _write_raw_records(
                raw_dir / "shard-b" / "output" / filename,
                ids[150:],
                successes=set(),
            )
            env = {
                "OPENAI_API_KEY": "sk-test",
                "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1",
            }
            with _pin_ok():
                gate = check_online_mind2web_official_prerequisites(
                    fixture["store"],
                    agent_name="agent",
                    env=env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    require_reference_lengths=True,
                    require_clean_egress=True,
                    require_benchmark_clean=True,
                    require_full_coverage=True,
                )
            self.assertTrue(gate["passed"], gate["reason"])
            self.assertTrue(gate["reference_lengths_complete"])
            self.assertTrue(gate["checks"]["clean_egress_ok"])

            with _pin_ok():
                dry = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    execute=False,
                )
            self.assertFalse(dry["recorded"])
            self.assertTrue(dry["would_record"])
            self.assertFalse(dry["official"])
            self.assertIsNone(dry["official_score"])
            self.assertFalse(dry["official_leaderboard"])
            manifest = fixture["store"].load_manifest()
            self.assertIsNone(manifest["official_score"])
            self.assertFalse(manifest["official_leaderboard"])
            self.assertFalse(manifest["official"])
            self.assertFalse(
                (fixture["run_dir"] / "scorer" / "online_mind2web_official_evidence.json").exists()
            )
            self.assertFalse(
                (fixture["run_dir"] / "scorer" / "online_webjudge_raw.jsonl").exists()
            )

            with _pin_ok():
                recorded = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    execute=True,
                )
            self.assertTrue(recorded["recorded"], recorded)
            self.assertTrue(recorded["official"])
            self.assertEqual(recorded["official_score"], 50.0)
            self.assertTrue(recorded["official_leaderboard"])
            manifest = fixture["store"].load_manifest()
            self.assertEqual(manifest["official_score"], 50.0)
            self.assertTrue(manifest["official_leaderboard"])
            self.assertTrue(manifest["official"])
            self.assertTrue(manifest["promoted"])
            self.assertTrue(manifest["official_loop_r"]["promoted"])
            self.assertFalse(manifest["official_loop_r"]["blocked"])
            evidence_path = Path(recorded["evidence_path"])
            self.assertTrue(evidence_path.is_file())
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            self.assertEqual(evidence["metrics"]["average_sr"], 50.0)
            self.assertEqual(evidence["task_count"], 300)
            self.assertEqual(len(evidence["source_outputs"]), 2)
            self.assertEqual(
                evidence["raw_output_sha256"],
                hashlib.sha256(
                    (fixture["run_dir"] / "scorer" / "online_webjudge_raw.jsonl").read_bytes()
                ).hexdigest(),
            )
            self.assertEqual(len(evidence["evidence_hashes"]), 300 + 600)
            self.assertEqual(
                manifest["official_score_evidence_sha256"],
                hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
            )

    def test_finalize_failures_leave_official_false_and_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base, create_artifacts=True)
            ids = fixture["ids"]
            raw_full = _write_raw_records(
                base / "raw_full.jsonl",
                ids,
                successes=set(ids[:10]),
            )
            raw_subset = _write_raw_records(
                base / "raw_subset.jsonl",
                ids[:299],
                successes=set(ids[:10]),
            )
            good_env = {
                "OPENAI_API_KEY": "sk-test",
                "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK": "1",
            }

            def assert_blocked(result: dict, needle: str | None = None) -> None:
                self.assertFalse(result["recorded"])
                self.assertFalse(result["official"])
                self.assertIsNone(result["official_score"])
                self.assertFalse(result["official_leaderboard"])
                if needle:
                    self.assertIn(needle, result["reason"])
                manifest = fixture["store"].load_manifest()
                self.assertIsNone(manifest["official_score"])
                self.assertFalse(manifest["official_leaderboard"])
                self.assertFalse(manifest["official"])
                self.assertFalse(manifest.get("promoted"))
                self.assertFalse(manifest["official_loop_r"]["promoted"])
                self.assertTrue(manifest["official_loop_r"]["blocked"])

            # 1) missing clean-egress readiness
            with _pin_ok():
                no_egress = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env={"OPENAI_API_KEY": "sk-test"},
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    raw_output_path=raw_full,
                    execute=True,
                )
            assert_blocked(no_egress, "clean egress")

            # 2) subset raw WebJudge output
            with _pin_ok():
                subset = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=good_env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    raw_output_path=raw_subset,
                    execute=True,
                )
            assert_blocked(subset, "missing 1 expected task")

            # 3) missing expected reference length
            partial_lengths = dict(fixture["reference_lengths"])
            partial_lengths.pop(ids[0])
            with _pin_ok():
                no_lengths = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=good_env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=partial_lengths,
                    raw_output_path=raw_full,
                    execute=True,
                )
            assert_blocked(no_lengths, "reference lengths")

            # 4) dirty benchmark repo
            dirty_file = fixture["repo"] / "uncommitted.txt"
            dirty_file.write_text("dirty\n", encoding="utf-8")
            with _pin_ok():
                dirty = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=good_env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    raw_output_path=raw_full,
                    execute=True,
                )
            assert_blocked(dirty, "clean git worktree")
            dirty_file.unlink()

            # 5) unresolved dataset revision
            fixture["store"].update_manifest(
                dataset={
                    "hf_repo": suite_pin("online-mind2web")["dataset"],
                    "revision": None,
                    "revision_must_be_resolved": True,
                    "revision_source": "unresolved",
                }
            )
            with _pin_ok():
                unresolved = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=good_env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    raw_output_path=raw_full,
                    execute=True,
                )
            assert_blocked(unresolved, "revision_must_be_resolved")
            fixture["store"].update_manifest(
                dataset={
                    "hf_repo": suite_pin("online-mind2web")["dataset"],
                    "revision": "rev-test-123",
                    "revision_must_be_resolved": False,
                    "revision_source": "test",
                }
            )

            # 6) missing validated task artifact
            result_path = fixture["run_dir"] / "trajectories" / ids[0] / "result.json"
            saved = result_path.read_bytes()
            result_path.unlink()
            with _pin_ok():
                missing_artifact = finalize_online_mind2web_official_run(
                    fixture["store"],
                    agent_name="agent",
                    env=good_env,
                    upstream_root=fixture["upstream"],
                    repo_root=fixture["repo"],
                    expected_reference_lengths=fixture["reference_lengths"],
                    raw_output_path=raw_full,
                    execute=True,
                )
            assert_blocked(missing_artifact, "artifact validation failed")
            result_path.write_bytes(saved)

            # 7) wrong suite
            other = base / "other-run"
            other_store = RunStore(other)
            other_store.create_run(
                run_id="other",
                suite="mind2web2",
                track="official_candidate",
                code={},
                dataset={},
                runtime={},
                agent={},
                judge={},
            )
            wrong = finalize_online_mind2web_official_run(other_store, execute=True)
            self.assertFalse(wrong["recorded"])
            self.assertEqual(wrong["blocked"], "wrong_suite")
            self.assertIsNone(other_store.load_manifest()["official_score"])

    def test_full_set_submission_zip_packaging_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixture = _build_run(base, create_artifacts=True)
            ids = fixture["ids"]
            packaged = package_online_mind2web_full_submission(
                fixture["run_dir"],
                expected_reference_lengths=fixture["reference_lengths"],
                env={},
            )
            self.assertTrue(packaged["packaged"])
            self.assertTrue(packaged["verified"])
            self.assertTrue(packaged["full_set"])
            self.assertEqual(packaged["task_count"], 300)
            self.assertEqual(packaged["task_ids"], sorted(ids))
            self.assertTrue(packaged["reference_lengths_complete"])
            output = fixture["run_dir"] / "submission.zip"
            self.assertTrue(output.is_file())
            self.assertEqual(packaged["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
            with zipfile.ZipFile(output) as archive:
                names = archive.namelist()
            self.assertIn(f"{ids[0]}/result.json", names)
            self.assertIn(f"{ids[0]}/trajectory/0000.png", names)
            self.assertIn(f"{ids[-1]}/trajectory/0001.png", names)

            partial = dict(fixture["reference_lengths"])
            partial.pop(ids[0])
            missing_ref_out = fixture["run_dir"] / "missing-ref.zip"
            with self.assertRaises(ValueError):
                package_online_mind2web_full_submission(
                    fixture["run_dir"],
                    output_path=missing_ref_out,
                    expected_reference_lengths=partial,
                    env={},
                )
            self.assertFalse(missing_ref_out.exists())

            result_path = fixture["run_dir"] / "trajectories" / ids[0] / "result.json"
            saved = result_path.read_bytes()
            invalid_doc = json.loads(saved.decode("utf-8"))
            invalid_doc["action_history"][0].pop("thought")
            result_path.write_text(json.dumps(invalid_doc), encoding="utf-8")
            bad_out = fixture["run_dir"] / "bad.zip"
            with self.assertRaises(ValueError):
                package_online_mind2web_full_submission(
                    fixture["run_dir"],
                    output_path=bad_out,
                    expected_reference_lengths=fixture["reference_lengths"],
                    env={},
                )
            self.assertFalse(bad_out.exists())
            result_path.write_bytes(saved)

            result_path.unlink()
            missing_out = fixture["run_dir"] / "missing-task.zip"
            with self.assertRaises(ValueError):
                package_online_mind2web_full_submission(
                    fixture["run_dir"],
                    output_path=missing_out,
                    expected_reference_lengths=fixture["reference_lengths"],
                    env={},
                )
            self.assertFalse(missing_out.exists())


class OnlineNotebookWiring(unittest.TestCase):
    def test_notebooks_use_online_official_manifest_rollout_finalize_and_packaging(self):
        nb3 = json.loads(
            (ROOT / "notebooks" / "03_online_mind2web_shard.ipynb").read_text(encoding="utf-8")
        )
        nb4 = json.loads(
            (ROOT / "notebooks" / "04_aggregate.ipynb").read_text(encoding="utf-8")
        )
        text3 = "\n".join("".join(cell.get("source", [])) for cell in nb3["cells"])
        text4 = "\n".join("".join(cell.get("source", [])) for cell in nb4["cells"])
        for needle in (
            "prepare_online_official_task_manifest",
            "load_run_online_official_task_manifest",
            "resolve_online_reference_lengths",
            "run_online_mind2web_rollout",
            "run_scorer_shard",
            "ONLINE_MIND2WEB_ANSWERS_PER_TASK",
            "build_write_interception_config",
            "validate_online_mind2web_artifact",
            "online_clean_egress_readiness",
            "execute=False",
        ):
            self.assertIn(needle, text3)
        for needle in (
            "finalize_online_mind2web_official_run",
            "package_online_mind2web_full_submission",
            "RECORD_OFFICIAL = False",
            "execute=RECORD_OFFICIAL",
            "package_submission_zip",
            "package_verified_submission",
        ):
            self.assertIn(needle, text4)

    def test_online_official_script_plan_shards_and_help(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = ROOT / "scripts" / "colab_online_mind2web_official.py"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "plan-shards",
                    "--run-dir",
                    str(Path(tmp) / "run"),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            plan = json.loads(completed.stdout)
            self.assertEqual(plan["shard_count"], 6)
            self.assertEqual(plan["shard_size"], 50)
            self.assertEqual(len(plan["shards"]), 6)
            help_result = subprocess.run(
                [sys.executable, str(script), "--help"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            for action in (
                "prepare-manifest",
                "rollout",
                "score-shard",
                "package-submission",
                "finalize",
                "gate",
            ):
                self.assertIn(action, help_result.stdout)


if __name__ == "__main__":
    unittest.main()
