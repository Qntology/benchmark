"""Non-official Colab entrypoints: OSWorld v2.1 local + minecraft_like sim."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import osworld_v21_local  # noqa: E402
from benchloop.colab import nonofficial  # noqa: E402
from benchloop.colab.nonofficial import (  # noqa: E402
    LOUIS_VISION_ROOT_ENV,
    MINECRAFT_DEFAULT_SEEDS,
    MINECRAFT_REQUIRED_RUNGS,
    plan_minecraft_sim_sweep,
    plan_osworld_local,
    resolve_louis_vision_root,
    run_minecraft_sim_sweep,
    run_osworld_local,
    validate_minecraft_seed_report,
)
from benchloop.manifest import REPO_ROOT  # noqa: E402


def _seed_report(seed: int, **overrides):
    state_hash = hashlib.sha256(f"mock-seed-{seed}".encode("utf-8")).hexdigest()
    report = {
        "schema": "minecraft_like_local_baseline_v1",
        "profile": "minecraft_like",
        "interface_mode": "api_assisted",
        "seed": seed,
        "world": {"cells": 64, "block_dims": [64, 64], "blocks_generated": 100},
        "initial_state_hash": hashlib.sha256(b"initial").hexdigest(),
        "state_hash": state_hash,
        "actions": 100 + seed,
        "tick": 1000 + seed,
        "events": 50 + seed,
        "event_counts": {"milestone_reached": 13},
        "audit_command_probe": [
            "command_allowed=false",
            "set_game_mode_allowed=false",
        ],
        "milestones_reached": 13,
        "ladder_len": 13,
        "supported_rungs": 13,
        "score_pct": 100.0,
        "next": None,
        "rungs": [
            {
                "index": index,
                "id": rung_id,
                "label": rung_id,
                "supported": True,
                "reached": True,
                "reached_tick": index + 1,
            }
            for index, rung_id in enumerate(MINECRAFT_REQUIRED_RUNGS)
        ],
        "inventory": {"log": 3},
        "official_leaderboard": False,
        "official_score": None,
        "note": "local sandbox-game minecraft_like simulator baseline; NOT an official CUA-bench Game score",
    }
    report.update(overrides)
    return report


def _fake_louis_vision(root: Path, *, with_example: bool = True) -> Path:
    apps_vision = root / "apps" / "vision"
    apps_vision.mkdir(parents=True, exist_ok=True)
    (apps_vision / "Cargo.toml").write_text(
        "[workspace]\nmembers = ['crates/sandbox-game']\n", encoding="utf-8"
    )
    if with_example:
        example = (
            apps_vision
            / "crates"
            / "sandbox-game"
            / "examples"
            / "ladder_baseline.rs"
        )
        example.parent.mkdir(parents=True, exist_ok=True)
        example.write_text("// mock ladder_baseline example\n", encoding="utf-8")
    return root


class OSWorldLocalNonOfficial(unittest.TestCase):
    def test_plan_mode_guardrails_and_no_runner_or_catalog_read(self):
        with mock.patch.object(
            osworld_v21_local,
            "load_local_scenarios",
            side_effect=AssertionError("plan mode must not read local_scenarios.json"),
        ), mock.patch.object(
            osworld_v21_local,
            "run_local_scenarios",
            side_effect=AssertionError("plan mode must not run scenarios"),
        ):
            result = plan_osworld_local()
        self.assertFalse(result["executed"])
        self.assertTrue(result["ok"])
        self.assertFalse(result["blocked"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse(result["official_leaderboard"])
        self.assertFalse(result["leaderboard_comparison"])
        self.assertTrue(result["non_official"])
        self.assertTrue(result["not_official_osworld"])
        self.assertFalse(result["full_official_run"])
        self.assertEqual(result["scoring_mode"], "internal_scenario")
        self.assertEqual(result["suite"], "osworld-v2.1")
        self.assertEqual(result["scenario_count"], 9)
        self.assertIn("OSW21-000", result["scenario_ids"])
        self.assertIn("OSW21-103", result["scenario_ids"])
        self.assertNotIn("OSWL-07", result["scenario_ids"])
        self.assertIsNone(result["record"])
        self.assertTrue(result["writes"]["repo_local"])
        self.assertIn("ledger/evidence/osworld_v21_local", result["writes"]["note"])
        self.assertIn("official=false", result["note"])
        self.assertEqual(result["plan"]["runner"], "run_local_scenarios")

    def test_plan_rejects_unknown_scenario_id(self):
        with self.assertRaises(ValueError):
            plan_osworld_local(scenario_ids=["OSW21-NOPE"])

    def test_execute_returns_non_official_record_shape(self):
        fake_record = {
            "run_id": "test-osw21-colab",
            "created_at": "2026-12-23T00:00:00+00:00",
            "suite": "osworld-v2.1",
            "official": False,
            "official_score": None,
            "scoring_mode": "internal_scenario",
            "scenario_count": 9,
            "passed_count": 9,
            "failed_count": 0,
            "score": 1.0,
            "all_passed": True,
            "evidence_dir": "/tmp/osw21local-test",
            "scenarios": [
                {
                    "scenario_id": "OSW21-000",
                    "showcase_task_id": None,
                    "kind": "task_manifest_integrity",
                    "status": "passed",
                    "score": 1.0,
                    "checks_passed": 6,
                    "checks_total": 6,
                }
            ],
        }
        with mock.patch.object(
            osworld_v21_local, "run_local_scenarios", return_value=fake_record
        ) as runner:
            result = run_osworld_local(
                execute=True,
                run_id="test-osw21-colab",
                write_ledger=False,
            )
        runner.assert_called_once_with(
            run_id="test-osw21-colab",
            write_ledger=False,
            scenario_ids=None,
        )
        self.assertTrue(result["executed"])
        self.assertTrue(result["ok"])
        self.assertFalse(result["blocked"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse(result["official_leaderboard"])
        self.assertFalse(result["leaderboard_comparison"])
        self.assertEqual(result["scoring_mode"], "internal_scenario")
        self.assertTrue(result["not_official_osworld"])
        self.assertFalse(result["full_official_run"])
        self.assertEqual(result["run_id"], "test-osw21-colab")
        self.assertEqual(result["passed_count"], 9)
        self.assertEqual(result["record"]["run_id"], "test-osw21-colab")
        self.assertFalse(result["record"]["official"])
        self.assertIsNone(result["record"]["official_score"])
        self.assertEqual(result["record"]["scoring_mode"], "internal_scenario")
        self.assertFalse(result["record"]["leaderboard_comparison"])

    def test_execute_fails_closed_if_runner_claims_official(self):
        fake_record = {
            "run_id": "bad",
            "official": True,
            "official_score": 1.0,
            "scoring_mode": "internal_scenario",
            "scenario_count": 9,
            "passed_count": 9,
            "failed_count": 0,
            "all_passed": True,
        }
        with mock.patch.object(
            osworld_v21_local, "run_local_scenarios", return_value=fake_record
        ):
            result = run_osworld_local(execute=True, run_id="bad")
        self.assertFalse(result["executed"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["blocked"], "osworld_local_run_failed")
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertIsNone(result["record"])


class MinecraftSimNonOfficial(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bench_mc_nonofficial_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_plan_mode_default_no_subprocess_and_guardrails(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"
        with mock.patch.object(
            nonofficial.subprocess,
            "run",
            side_effect=AssertionError("plan mode must not invoke cargo"),
        ):
            result = run_minecraft_sim_sweep(
                execute=False,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1, 2],
            )
        self.assertFalse(result["executed"])
        self.assertTrue(result["ok"])
        self.assertIsNone(result["blocked"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse(result["official_leaderboard"])
        self.assertFalse(result["leaderboard_comparison"])
        self.assertTrue(result["not_cua_bench_official"])
        self.assertTrue(result["non_official"])
        self.assertEqual(result["scoring_mode"], "internal_scenario")
        self.assertEqual(result["suite"], "minecraft")
        self.assertEqual(result["profile"], "minecraft_like")
        self.assertEqual(result["interface_mode"], "api_assisted")
        self.assertFalse(result["parallel"])
        self.assertEqual(result["max_concurrency"], 1)
        self.assertTrue(result["sequential"])
        self.assertFalse(result["gpu_required"])
        self.assertFalse(result["cuda_required"])
        self.assertFalse(result["sidecar_required"])
        self.assertFalse(result["network_required"])
        self.assertEqual(result["seeds"], [1, 2])
        self.assertEqual(result["seed_count"], 2)
        self.assertIsNone(result["record"])
        self.assertFalse(run_dir.exists())
        commands = result["plan"]["commands"]
        self.assertEqual([item["seed"] for item in commands], [1, 2])
        for command in commands:
            argv = command["argv"]
            self.assertEqual(
                argv[:8],
                [
                    "cargo",
                    "run",
                    "--offline",
                    "-p",
                    "sandbox-game",
                    "--example",
                    "ladder_baseline",
                    "--",
                ],
            )
            self.assertEqual(argv[8:10], ["--seed", str(command["seed"])])
            self.assertEqual(argv[10], "--out")
            for forbidden in ("--device", "cpu", "cuda", "--cuda"):
                self.assertNotIn(forbidden, argv)
        self.assertFalse(result["plan"]["shell"])
        self.assertTrue(result["plan"]["sequential"])
        self.assertEqual(result["plan"]["max_concurrency"], 1)

    def test_default_seed_sweep_matches_recorded_baseline(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        plan = plan_minecraft_sim_sweep(
            louis_vision_root=repo,
            run_dir=self.tmp / "run",
        )
        self.assertEqual(len(plan["seeds"]), 31)
        self.assertEqual(plan["seeds"], list(MINECRAFT_DEFAULT_SEEDS))
        self.assertEqual(plan["seeds"][:30], list(range(1, 31)))
        self.assertEqual(plan["seeds"][-1], 20261222)
        self.assertEqual(len(plan["plan"]["commands"]), 31)

    def test_resolve_root_precedence(self):
        explicit = resolve_louis_vision_root(
            self.tmp / "explicit",
            env={LOUIS_VISION_ROOT_ENV: str(self.tmp / "env-root")},
        )
        self.assertEqual(explicit, self.tmp / "explicit")
        from_env = resolve_louis_vision_root(
            None, env={LOUIS_VISION_ROOT_ENV: str(self.tmp / "env-root")}
        )
        self.assertEqual(from_env, self.tmp / "env-root")
        sibling = resolve_louis_vision_root(None, env={})
        self.assertEqual(sibling, REPO_ROOT.parent / "louis-vision")

    def test_missing_repo_fails_closed_in_plan_and_execute(self):
        missing = self.tmp / "missing-louis-vision"
        run_dir = self.tmp / "run"
        with mock.patch.object(
            nonofficial.subprocess,
            "run",
            side_effect=AssertionError("blocked repo must not invoke subprocess"),
        ):
            plan = plan_minecraft_sim_sweep(
                louis_vision_root=missing, run_dir=run_dir, seeds=[1]
            )
            result = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=missing,
                run_dir=run_dir,
                seeds=[1],
            )
        for outcome in (plan, result):
            self.assertFalse(outcome["ok"])
            self.assertEqual(outcome["blocked"], "missing_louis_vision_repo")
            self.assertFalse(outcome["executed"])
            self.assertFalse(outcome["official"])
            self.assertIsNone(outcome["official_score"])
            self.assertFalse(outcome["official_leaderboard"])
            self.assertFalse(outcome["leaderboard_comparison"])
            self.assertIsNone(outcome["record"])
            self.assertEqual(outcome["plan"]["commands"], [])
        self.assertFalse(run_dir.exists())

    def test_missing_example_fails_closed(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision", with_example=False)
        plan = plan_minecraft_sim_sweep(
            louis_vision_root=repo, run_dir=self.tmp / "run", seeds=[1]
        )
        self.assertFalse(plan["ok"])
        self.assertEqual(plan["blocked"], "missing_louis_vision_example")
        self.assertFalse(plan["executed"])
        self.assertFalse(plan["official"])
        self.assertIsNone(plan["official_score"])
        self.assertEqual(plan["plan"]["commands"], [])

    def test_execute_mock_simulator_validates_and_records_sequentially(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"
        calls = []

        def fake_run(argv, **kwargs):
            calls.append((list(argv), dict(kwargs)))
            seed = int(argv[argv.index("--seed") + 1])
            out_path = Path(argv[argv.index("--out") + 1])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            report = _seed_report(seed)
            out_path.write_text(json.dumps(report), encoding="utf-8")
            return subprocess.CompletedProcess(
                argv, 0, stdout=json.dumps(report), stderr=""
            )

        with mock.patch.object(
            nonofficial.subprocess, "run", side_effect=fake_run
        ):
            result = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1, 2],
                timeout_s=12.5,
            )
        self.assertTrue(result["executed"])
        self.assertTrue(result["ok"])
        self.assertIsNone(result["blocked"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse(result["official_leaderboard"])
        self.assertFalse(result["leaderboard_comparison"])
        self.assertTrue(result["not_cua_bench_official"])
        self.assertEqual(result["scoring_mode"], "internal_scenario")
        self.assertFalse(result["parallel"])
        self.assertEqual(result["max_concurrency"], 1)
        self.assertFalse(result["gpu_required"])
        self.assertFalse(result["cuda_required"])
        self.assertFalse(result["sidecar_required"])
        self.assertFalse(result["network_required"])
        self.assertEqual(len(calls), 2)
        executed_seeds = []
        for argv, kwargs in calls:
            executed_seeds.append(int(argv[argv.index("--seed") + 1]))
            self.assertIs(kwargs["shell"], False)
            self.assertEqual(kwargs["timeout"], 12.5)
            self.assertEqual(kwargs["cwd"], str(repo / "apps" / "vision"))
            for forbidden in ("--device", "cpu", "cuda"):
                self.assertNotIn(forbidden, argv)
        self.assertEqual(executed_seeds, [1, 2])

        record = result["record"]
        self.assertFalse(record["official"])
        self.assertIsNone(record["official_score"])
        self.assertFalse(record["official_leaderboard"])
        self.assertFalse(record["leaderboard_comparison"])
        self.assertTrue(record["not_cua_bench_official"])
        self.assertEqual(record["suite"], "minecraft")
        self.assertEqual(record["profile"], "minecraft_like")
        self.assertEqual(record["interface_mode"], "api_assisted")
        self.assertEqual(record["state"], "local_sim_target_met_not_official")
        self.assertEqual(record["metrics"]["milestones_reached"], 13)
        self.assertEqual(record["metrics"]["ladder_len"], 13)
        self.assertEqual(record["metrics"]["supported_rungs"], 13)
        self.assertEqual(record["seed_sweep"]["seeds"], [1, 2])
        self.assertEqual(record["seed_sweep"]["count"], 2)
        self.assertTrue(record["seed_sweep"]["all_reached_13"])
        self.assertEqual(record["seed_sweep"]["unique_state_hashes"], 2)
        self.assertFalse(record["parallel"])
        self.assertEqual(record["max_concurrency"], 1)
        self.assertFalse(record["gpu_required"])
        self.assertFalse(record["cuda_required"])
        self.assertFalse(record["sidecar_required"])
        self.assertFalse(record["network_required"])

        summary_path = run_dir / "summary.json"
        ledger_path = run_dir / "minecraft_sim_runs.jsonl"
        self.assertTrue(summary_path.is_file())
        self.assertTrue(ledger_path.is_file())
        self.assertTrue((run_dir / "seed_reports" / "seed_1.json").is_file())
        self.assertTrue((run_dir / "normalized" / "seed_2.json").is_file())
        normalized = json.loads(
            (run_dir / "normalized" / "seed_1.json").read_text(encoding="utf-8")
        )
        self.assertFalse(normalized["official"])
        self.assertIsNone(normalized["official_score"])
        self.assertFalse(normalized["official_leaderboard"])
        self.assertFalse(normalized["leaderboard_comparison"])
        self.assertTrue(normalized["not_cua_bench_official"])
        self.assertEqual(normalized["profile"], "minecraft_like")
        ledger_rows = [
            json.loads(line)
            for line in ledger_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(ledger_rows), 1)
        self.assertFalse(ledger_rows[0]["official"])
        self.assertIsNone(ledger_rows[0]["official_score"])
        self.assertFalse(ledger_rows[0]["official_leaderboard"])
        self.assertTrue(ledger_rows[0]["not_cua_bench_official"])
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["run_id"], record["run_id"])

    def test_execute_custom_ledger_path(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"
        custom_ledger = self.tmp / "custom_ledger.jsonl"

        def fake_run(argv, **kwargs):
            seed = int(argv[argv.index("--seed") + 1])
            out_path = Path(argv[argv.index("--out") + 1])
            out_path.write_text(json.dumps(_seed_report(seed)), encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        with mock.patch.object(
            nonofficial.subprocess, "run", side_effect=fake_run
        ):
            result = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[7],
                ledger_path=custom_ledger,
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["ledger_path"], str(custom_ledger))
        self.assertTrue(custom_ledger.is_file())
        self.assertFalse((run_dir / "minecraft_sim_runs.jsonl").exists())

    def test_missing_seed_output_fails_closed_without_recording(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"
        with mock.patch.object(
            nonofficial.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                ["cargo"], 0, stdout="", stderr=""
            ),
        ):
            result = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1],
            )
        self.assertTrue(result["executed"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["blocked"], "missing_seed_output")
        self.assertIsNone(result["record"])
        self.assertFalse(result["ledger_written"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse(result["official_leaderboard"])
        self.assertFalse((run_dir / "summary.json").exists())
        self.assertFalse((run_dir / "minecraft_sim_runs.jsonl").exists())

    def test_nonzero_simulator_exit_and_timeout_fail_closed(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"
        with mock.patch.object(
            nonofficial.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                ["cargo"], 1, stdout="", stderr="boom"
            ),
        ):
            failed = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1],
            )
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["blocked"], "simulator_failed")
        self.assertIsNone(failed["record"])
        self.assertFalse((run_dir / "summary.json").exists())

        with mock.patch.object(
            nonofficial.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(["cargo"], 5.0),
        ):
            timed_out = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1],
                timeout_s=5.0,
            )
        self.assertFalse(timed_out["ok"])
        self.assertEqual(timed_out["blocked"], "simulator_timeout")
        self.assertIsNone(timed_out["record"])
        self.assertFalse((run_dir / "summary.json").exists())

    def test_invalid_seed_report_claims_and_shape_rejected(self):
        valid = _seed_report(3)
        normalized = validate_minecraft_seed_report(valid, expected_seed=3)
        self.assertFalse(normalized["official"])
        self.assertIsNone(normalized["official_score"])
        self.assertFalse(normalized["official_leaderboard"])
        self.assertTrue(normalized["not_cua_bench_official"])
        self.assertEqual(normalized["scoring_mode"], "internal_scenario")
        self.assertEqual(normalized["seed"], 3)

        bad_cases = [
            _seed_report(3, official=True),
            _seed_report(3, official_score=1.0),
            _seed_report(3, official_leaderboard=True),
            _seed_report(3, leaderboard_comparison=True),
            _seed_report(3, profile="default"),
            _seed_report(3, ladder_len=12),
            _seed_report(3, supported_rungs=12),
            _seed_report(3, milestones_reached=12),
            _seed_report(3, score_pct=92.3),
            _seed_report(3, state_hash="not-a-sha256"),
            _seed_report(3, audit_command_probe=["allowed"]),
            _seed_report(3, rungs=valid["rungs"][:12]),
            _seed_report(3, interface_mode="vision_only"),
        ]
        for bad in bad_cases:
            with self.assertRaises(ValueError):
                validate_minecraft_seed_report(bad, expected_seed=3)
        with self.assertRaises(ValueError):
            validate_minecraft_seed_report(valid, expected_seed=4)

    def test_minimal_seed_report_is_normalized_without_optional_telemetry(self):
        minimal = _seed_report(5)
        for field in ("rungs", "actions", "tick", "events"):
            minimal.pop(field, None)
        normalized = validate_minecraft_seed_report(minimal, expected_seed=5)
        self.assertEqual(len(normalized["rungs"]), 13)
        self.assertEqual(normalized["actions"], 0)
        self.assertEqual(normalized["tick"], 0)
        self.assertEqual(normalized["events"], 0)
        self.assertFalse(normalized["official"])
        self.assertIsNone(normalized["official_score"])
        self.assertTrue(normalized["not_cua_bench_official"])

    def test_execute_invalid_seed_report_fails_closed(self):
        repo = _fake_louis_vision(self.tmp / "louis-vision")
        run_dir = self.tmp / "run"

        def fake_run(argv, **kwargs):
            seed = int(argv[argv.index("--seed") + 1])
            out_path = Path(argv[argv.index("--out") + 1])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(_seed_report(seed, official_leaderboard=True)),
                encoding="utf-8",
            )
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        with mock.patch.object(
            nonofficial.subprocess, "run", side_effect=fake_run
        ):
            result = run_minecraft_sim_sweep(
                execute=True,
                louis_vision_root=repo,
                run_dir=run_dir,
                seeds=[1],
            )
        self.assertFalse(result["ok"])
        self.assertEqual(result["blocked"], "invalid_seed_report")
        self.assertIsNone(result["record"])
        self.assertFalse(result["ledger_written"])
        self.assertFalse(result["official"])
        self.assertIsNone(result["official_score"])
        self.assertFalse((run_dir / "summary.json").exists())
        self.assertFalse((run_dir / "minecraft_sim_runs.jsonl").exists())

    def test_parse_seed_spec_and_normalize_seeds(self):
        self.assertEqual(nonofficial.parse_seed_spec("1-3,7"), [1, 2, 3, 7])
        self.assertEqual(nonofficial.normalize_seeds([1, 2]), [1, 2])
        with self.assertRaises(ValueError):
            nonofficial.normalize_seeds([1, 1])
        with self.assertRaises(ValueError):
            nonofficial.normalize_seeds([-1])
        with self.assertRaises(ValueError):
            nonofficial.normalize_seeds("3-1")


class ColabNonOfficialNotebooksAndCLI(unittest.TestCase):
    def _load_generator(self):
        path = ROOT / "scripts" / "create_colab_notebooks.py"
        spec = importlib.util.spec_from_file_location(
            "create_colab_notebooks_test", path
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        return module

    def test_generator_includes_06_07_defaults_and_no_outputs_secrets(self):
        generator = self._load_generator()
        names = list(generator.NOTEBOOKS)
        expected = [
            "00_preflight.ipynb",
            "01_bootstrap.ipynb",
            "02_mind2web2_shard.ipynb",
            "03_online_mind2web_shard.ipynb",
            "04_aggregate.ipynb",
            "05_candle_gpu_backend.ipynb",
            "06_colab_osworld_local.ipynb",
            "07_colab_minecraft_sim.ipynb",
        ]
        for filename in expected:
            self.assertIn(filename, names)
        self.assertEqual(generator.validate_notebooks(ROOT / "notebooks"), [])
        secret_patterns = [
            re.compile(r"sk-[A-Za-z0-9_\-]{12,}"),
            re.compile(r"hf_[A-Za-z0-9]{12,}"),
        ]
        for filename in expected:
            path = ROOT / "notebooks" / filename
            self.assertTrue(path.is_file(), filename)
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["nbformat"], 4)
            self.assertTrue(document["cells"], filename)
            for cell in document["cells"]:
                self.assertIn(cell["cell_type"], {"markdown", "code"})
                if cell["cell_type"] == "code":
                    self.assertEqual(cell.get("outputs"), [], filename)
                    self.assertIsNone(cell.get("execution_count"), filename)
                text = "".join(cell.get("source", []))
                for pattern in secret_patterns:
                    self.assertIsNone(pattern.search(text), filename)

        text06 = "\n".join(
            "".join(cell["source"])
            for cell in json.loads(
                (ROOT / "notebooks" / "06_colab_osworld_local.ipynb").read_text(
                    encoding="utf-8"
                )
            )["cells"]
        )
        self.assertIn("run_osworld_local", text06)
        self.assertIn("EXECUTE = False", text06)
        self.assertIn("execute=EXECUTE", text06)
        self.assertNotIn("execute=True", text06)
        self.assertNotIn("--execute", text06)
        self.assertIn("NON-OFFICIAL", text06)
        self.assertIn("official_score", text06)
        self.assertIn("internal_scenario", text06)
        self.assertIn("leaderboard_comparison", text06)

        text07 = "\n".join(
            "".join(cell["source"])
            for cell in json.loads(
                (ROOT / "notebooks" / "07_colab_minecraft_sim.ipynb").read_text(
                    encoding="utf-8"
                )
            )["cells"]
        )
        self.assertIn("run_minecraft_sim_sweep", text07)
        self.assertIn("LOUIS_VISION_ROOT", text07)
        self.assertIn("BENCHLOOP_LOUIS_VISION_ROOT", text07)
        self.assertIn("EXECUTE = False", text07)
        self.assertIn("execute=EXECUTE", text07)
        self.assertNotIn("execute=True", text07)
        self.assertNotIn("--execute", text07)
        self.assertIn("NON-OFFICIAL", text07)
        self.assertIn("official_leaderboard", text07)
        self.assertIn("not_cua_bench_official", text07)
        self.assertIn("gpu_required", text07)

    def test_cli_plan_mode_smoke(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "colab_osworld_local.py"),
                "--json",
            ],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            shell=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertFalse(payload["executed"])
        self.assertFalse(payload["official"])
        self.assertIsNone(payload["official_score"])
        self.assertFalse(payload["leaderboard_comparison"])
        self.assertEqual(payload["scoring_mode"], "internal_scenario")
        self.assertEqual(payload["scenario_count"], 9)
        human = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "colab_osworld_local.py")],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            shell=False,
        )
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn("NON-OFFICIAL", human.stdout)
        self.assertIn("official=false", human.stdout)
        self.assertIn("official_score=null", human.stdout)
        self.assertIn("scoring_mode=internal_scenario", human.stdout)
        self.assertIn("plan_only=true", human.stdout)

        tmp = Path(tempfile.mkdtemp(prefix="bench_mc_cli_"))
        try:
            repo = _fake_louis_vision(tmp / "louis-vision")
            run_dir = tmp / "run"
            mc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "colab_minecraft_sim.py"),
                    "--json",
                    "--louis-vision-root",
                    str(repo),
                    "--run-dir",
                    str(run_dir),
                    "--seeds",
                    "1,2",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                shell=False,
            )
            self.assertEqual(mc.returncode, 0, mc.stderr)
            mc_payload = json.loads(mc.stdout)
            self.assertFalse(mc_payload["executed"])
            self.assertTrue(mc_payload["ok"])
            self.assertFalse(mc_payload["official"])
            self.assertIsNone(mc_payload["official_score"])
            self.assertFalse(mc_payload["official_leaderboard"])
            self.assertFalse(mc_payload["leaderboard_comparison"])
            self.assertTrue(mc_payload["not_cua_bench_official"])
            self.assertEqual(mc_payload["scoring_mode"], "internal_scenario")
            self.assertFalse(run_dir.exists())
            mc_human = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "colab_minecraft_sim.py"),
                    "--louis-vision-root",
                    str(repo),
                    "--run-dir",
                    str(run_dir),
                    "--seeds",
                    "1,2",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                shell=False,
            )
            self.assertEqual(mc_human.returncode, 0, mc_human.stderr)
            self.assertIn("NON-OFFICIAL", mc_human.stdout)
            self.assertIn("official=false", mc_human.stdout)
            self.assertIn("official_score=null", mc_human.stdout)
            self.assertIn("official_leaderboard=false", mc_human.stdout)
            self.assertIn("plan_only=true", mc_human.stdout)

            missing = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "colab_minecraft_sim.py"),
                    "--json",
                    "--louis-vision-root",
                    str(tmp / "missing-louis-vision"),
                    "--run-dir",
                    str(run_dir),
                    "--seeds",
                    "1",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                shell=False,
            )
            self.assertEqual(missing.returncode, 1, missing.stderr)
            missing_payload = json.loads(missing.stdout)
            self.assertFalse(missing_payload["ok"])
            self.assertEqual(
                missing_payload["blocked"], "missing_louis_vision_repo"
            )
            self.assertFalse(missing_payload["executed"])
            self.assertFalse(missing_payload["official"])
            self.assertIsNone(missing_payload["official_score"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
