"""Local non-official tracks helper tests (plan mode and mocked sequential runs)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_local_nonofficial_tracks.py"


def load_script_module():
    spec = importlib.util.spec_from_file_location("run_local_nonofficial_tracks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _v21_payload():
    return {
        "run_id": "osw21local-test",
        "scenario_count": 9,
        "passed_count": 9,
        "failed_count": 0,
        "score": 1.0,
        "official": False,
        "official_score": None,
        "all_passed": True,
        "scenarios": [
            {
                "scenario_id": f"OSW21-{i:03d}",
                "status": "passed",
                "checks_passed": 2,
                "checks_total": 2,
            }
            for i in range(9)
        ],
    }


def _oswl_payload(task_id: str, *, failed: bool = False):
    checks = [
        {"name": "check_a", "ok": True},
        {"name": "check_b", "ok": not failed},
    ]
    return {
        "run_id": f"oswl{task_id[-2:]}-test",
        "task_id": task_id,
        "status": "failed" if failed else "passed",
        "score": 0.0 if failed else 1.0,
        "official": False,
        "scoring_mode": "internal_scenario",
        "details": {
            "checks": checks,
            **({"failed_check": "check_b"} if failed else {}),
        },
    }


def _minecraft_payload():
    return {
        "run_id": "mclike-local-test",
        "suite": "minecraft",
        "profile": "minecraft_like",
        "interface_mode": "api_assisted",
        "state": "local_sim_target_met_not_official",
        "official_leaderboard": False,
        "official_score": None,
        "target_met_on_local_sim": True,
        "metrics": {
            "milestones_reached": 13,
            "ladder_len": 13,
            "supported_rungs": 13,
            "score_pct": 100.0,
        },
        "seed_sweep": {
            "seeds": list(range(1, 31)),
            "count": 30,
            "all_reached_13": True,
            "unique_state_hashes": 30,
        },
        "unsupported_rungs": [],
    }


class _Completed:
    def __init__(self, returncode: int, stdout: str):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = ""


class LocalNonofficialTracks(unittest.TestCase):
    def test_plan_mode_starts_no_processes_and_uses_default_cuda(self):
        module = load_script_module()
        with mock.patch.object(
            module.subprocess,
            "run",
            side_effect=AssertionError("subprocess.run called in plan mode"),
        ), mock.patch.object(
            module.subprocess,
            "Popen",
            side_effect=AssertionError("subprocess.Popen called in plan mode"),
        ):
            report = module.build_plan()
        self.assertEqual(report["mode"], "plan")
        self.assertFalse(report["executed"])
        self.assertIsNone(report["ok"])
        self.assertFalse(report["official"])
        self.assertIsNone(report["official_score"])
        tracks = {t["name"]: t for t in report["tracks"]}
        self.assertEqual(set(tracks), {"osworld-v21", "osworld-local", "minecraft"})
        self.assertEqual(len(tracks["osworld-v21"]["planned_commands"]), 1)
        self.assertEqual(len(tracks["osworld-local"]["planned_commands"]), 7)
        self.assertEqual(len(tracks["minecraft"]["planned_commands"]), 1)
        for track in tracks.values():
            self.assertFalse(track["official"])
            self.assertIsNone(track["official_score"])
            self.assertFalse(track["executed"])
            for cmd in track["planned_commands"]:
                joined = " ".join(cmd)
                self.assertNotIn("--device", joined)
                self.assertNotIn("cpu", joined.lower())
        self.assertTrue(tracks["osworld-v21"]["recorded"]["ok"])
        self.assertTrue(tracks["osworld-local"]["recorded"]["ok"])
        self.assertTrue(tracks["minecraft"]["recorded"]["ok"])
        self.assertIn("osworld_local_scripts", report["static_checks"])

    def test_mocked_execute_runs_sequentially_and_parses_summary(self):
        module = load_script_module()
        calls = []
        active = {"count": 0}

        def fake_run(cmd, **kwargs):
            self.assertEqual(active["count"], 0, "subprocesses overlapped")
            active["count"] += 1
            try:
                self.assertFalse(kwargs.get("shell"))
                joined = " ".join(cmd)
                self.assertNotIn("--device", joined)
                calls.append(cmd)
                if "run_osworld_v21_local_scenarios.py" in joined:
                    return _Completed(0, json.dumps(_v21_payload()))
                if "run_osworld_local_scenario" in joined:
                    index = int(Path(cmd[1]).stem[-2:])
                    return _Completed(0, json.dumps(_oswl_payload(f"OSWL-{index:02d}")))
                if "record_minecraft_like_local_run.py" in joined:
                    return _Completed(0, json.dumps(_minecraft_payload()))
                raise AssertionError(f"unexpected command: {cmd}")
            finally:
                active["count"] -= 1

        with mock.patch.object(module.subprocess, "run", side_effect=fake_run), mock.patch.object(
            module.subprocess,
            "Popen",
            side_effect=AssertionError("Popen must not be used"),
        ):
            report = module.run_execute()
        self.assertTrue(report["executed"])
        self.assertTrue(report["ok"])
        self.assertFalse(report["official"])
        self.assertIsNone(report["official_score"])
        self.assertEqual(report["blockers"], [])
        self.assertEqual(len(calls), 9)
        tracks = {t["name"]: t for t in report["tracks"]}
        self.assertEqual(tracks["osworld-v21"]["passed_count"], 9)
        self.assertEqual(tracks["osworld-local"]["passed_count"], 7)
        self.assertEqual(tracks["osworld-local"]["checks_passed"], 14)
        self.assertEqual(tracks["osworld-local"]["checks_total"], 14)
        self.assertTrue(all(s["official"] is False for s in tracks["osworld-local"]["scenarios"]))
        self.assertEqual(tracks["minecraft"]["metrics"]["milestones_reached"], 13)
        self.assertEqual(tracks["minecraft"]["seed_sweep"]["count"], 30)
        self.assertFalse(tracks["minecraft"]["official_leaderboard"])
        self.assertIsNone(tracks["minecraft"]["official_score"])

    def test_mocked_osworld_local_failure_is_reported_not_hidden(self):
        module = load_script_module()

        def fake_run(cmd, **kwargs):
            joined = " ".join(cmd)
            index = int(Path(cmd[1]).stem[-2:])
            if index == 3:
                return _Completed(1, json.dumps(_oswl_payload("OSWL-03", failed=True)))
            return _Completed(0, json.dumps(_oswl_payload(f"OSWL-{index:02d}")))

        with mock.patch.object(module.subprocess, "run", side_effect=fake_run):
            report = module.run_execute(selected=["osworld-local"])
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["tracks"]), 1)
        track = report["tracks"][0]
        self.assertFalse(track["ok"])
        self.assertEqual(track["passed_count"], 6)
        failed = [s for s in track["scenarios"] if not s["ok"]]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["task_id"], "OSWL-03")
        self.assertEqual(failed[0]["failed_check"], "check_b")
        self.assertTrue(any("OSWL-03" in b for b in report["blockers"]))

    def test_main_plan_emits_json_without_execution(self):
        module = load_script_module()
        out = io.StringIO()
        with mock.patch.object(
            module.subprocess,
            "run",
            side_effect=AssertionError("subprocess.run called in plan mode"),
        ), contextlib.redirect_stdout(out):
            code = module.main([])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["schema"], "benchloop_local_nonofficial_tracks_v1")
        self.assertEqual(report["mode"], "plan")
        self.assertFalse(report["official"])
        self.assertIsNone(report["official_score"])


if __name__ == "__main__":
    unittest.main()
