#!/usr/bin/env python3
"""Sequential verification helper for the LOCAL non-official tracks.

Tracks (all ``official:false`` / NOT leaderboard scores):
  1. OSWorld v2.1 local scenarios (``run_osworld_v21_local_scenarios.py --json``)
  2. OSWorld-local OSWL-01..07 on Windows with the default CUDA device
  3. Minecraft ``minecraft_like`` recorded 13/13 seed sweep
     (``record_minecraft_like_local_run.py --print-only``)

Default mode is a read-only plan: it never starts a subprocess or uses the GPU.
Pass ``--execute`` to run the tracks strictly sequentially (one subprocess at a
time).  This helper never passes ``--device cpu`` and never starts a VM, Docker,
KVM, Tauri dev server, or network call.  The report is one JSON object.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

OSWORLD_V21_SCRIPT = "scripts/run_osworld_v21_local_scenarios.py"
OSWORLD_LOCAL_SCRIPTS = [
    f"scripts/run_osworld_local_scenario{i:02d}.py" for i in range(1, 8)
]
MINECRAFT_SCRIPT = "scripts/record_minecraft_like_local_run.py"
OSWL_IDS = [f"OSWL-{i:02d}" for i in range(1, 8)]
TRACKS = ("osworld-v21", "osworld-local", "minecraft")
DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
DEFAULT_NODE_PATH = Path(r"C:\Users\HP\Documents\GitHub\_pwtools\node_modules")
DEFAULT_PYTHON3_DIR = Path(os.environ.get("TEMP", r"C:\Users\HP\AppData\Local\Temp")) / "pwtools"
DEFAULT_PYTHONHOME = Path(r"C:\Python314")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _base_report(root: Path) -> dict[str, Any]:
    return {
        "schema": "benchloop_local_nonofficial_tracks_v1",
        "generated_at": _now(),
        "official": False,
        "official_score": None,
        "official_leaderboard": False,
        "non_official": True,
        "concurrency": "one_subprocess_at_a_time",
        "device_policy": "default_cuda_for_osworld_local_no_device_cpu",
        "root": str(root),
    }


def validate_recorded_osworld_v21(root: Path) -> dict[str, Any]:
    ledger = root / "ledger" / "osworld_v21_local_runs.jsonl"
    rows = _read_jsonl(ledger)
    if not rows:
        return {"ok": False, "error": f"no records in {ledger}"}
    last = rows[-1]
    ok = bool(
        last.get("scenario_count") == 9
        and last.get("passed_count") == 9
        and last.get("failed_count") == 0
        and last.get("all_passed") is True
        and last.get("official") is False
        and last.get("official_score") is None
    )
    return {
        "ok": ok,
        "run_id": last.get("run_id"),
        "scenario_count": last.get("scenario_count"),
        "passed_count": last.get("passed_count"),
        "failed_count": last.get("failed_count"),
        "official": last.get("official"),
        "official_score": last.get("official_score"),
    }


def validate_recorded_osworld_local(root: Path) -> dict[str, Any]:
    scenarios_path = root / "suites" / "osworld-local" / "scenarios.json"
    results_path = root / "ledger" / "task_results.jsonl"
    if not scenarios_path.is_file():
        return {"ok": False, "error": f"missing {scenarios_path}"}
    scenarios = json.loads(scenarios_path.read_text(encoding="utf-8")).get("scenarios", [])
    by_id = {s.get("id"): s for s in scenarios}
    rows = _read_jsonl(results_path)
    passed: list[str] = []
    failed: list[str] = []
    checks_total = 0
    run_ids: dict[str, str | None] = {}
    for sid in OSWL_IDS:
        scenario = by_id.get(sid)
        if not scenario:
            failed.append(f"{sid}: missing scenario")
            continue
        run_id = scenario.get("run_id")
        run_ids[sid] = run_id
        match = [r for r in rows if r.get("task_id") == sid and r.get("run_id") == run_id]
        if (
            scenario.get("status") == "passed"
            and scenario.get("score") == 1.0
            and match
            and match[-1].get("status") == "passed"
            and match[-1].get("official") is False
            and match[-1].get("scoring_mode") == "internal_scenario"
            and len(match[-1].get("details", {}).get("checks", []))
            == scenario.get("checks_passed")
            and all(c.get("ok") for c in match[-1].get("details", {}).get("checks", []))
        ):
            passed.append(sid)
            checks_total += int(scenario.get("checks_passed") or 0)
        else:
            failed.append(f"{sid}: recorded state mismatch")
    return {
        "ok": bool(len(passed) == 7 and not failed),
        "passed_count": len(passed),
        "failed": failed,
        "checks_total": checks_total,
        "run_ids": run_ids,
    }


def _load_minecraft_recorder(root: Path):
    script = root / MINECRAFT_SCRIPT
    spec = importlib.util.spec_from_file_location(
        "benchloop_record_minecraft_like_local_run", script
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_recorded_minecraft(root: Path) -> dict[str, Any]:
    seeds_dir = root / "ledger" / "minecraft_like_seeds"
    default_report = root / "ledger" / "minecraft_like_seed_20261222.json"
    if not seeds_dir.is_dir():
        return {"ok": False, "error": f"missing {seeds_dir}"}
    if not default_report.is_file():
        return {"ok": False, "error": f"missing {default_report}"}
    try:
        module = _load_minecraft_recorder(root)
        target = root / "contracts" / "leaderboard_targets_v1.json"
        if target.is_file():
            module.TARGET_PATH = target
        record = module.build_record(seeds_dir, default_report)
    except SystemExit as exc:
        return {"ok": False, "error": f"SystemExit: {exc}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    sweep = record.get("seed_sweep") or {}
    metrics = record.get("metrics") or {}
    ok = bool(
        record.get("profile") == "minecraft_like"
        and record.get("interface_mode") == "api_assisted"
        and record.get("official_leaderboard") is False
        and record.get("official_score") is None
        and metrics.get("milestones_reached") == 13
        and metrics.get("ladder_len") == 13
        and metrics.get("supported_rungs") == 13
        and metrics.get("score_pct") == 100.0
        and sweep.get("count") == 30
        and sweep.get("seeds") == list(range(1, 31))
        and sweep.get("all_reached_13") is True
        and sweep.get("unique_state_hashes") == 30
    )
    return {
        "ok": ok,
        "run_id": record.get("run_id"),
        "metrics": metrics,
        "seed_sweep": {k: v for k, v in sweep.items() if k != "seeds"},
        "profile": record.get("profile"),
        "interface_mode": record.get("interface_mode"),
        "official_leaderboard": record.get("official_leaderboard"),
        "official_score": record.get("official_score"),
    }


def _static_checks(root: Path) -> dict[str, bool]:
    parent = root.parent
    return {
        "osworld_v21_script": (root / OSWORLD_V21_SCRIPT).is_file(),
        "osworld_local_scripts": all((root / s).is_file() for s in OSWORLD_LOCAL_SCRIPTS),
        "osworld_local_app_binary": (
            parent / "premium-discount" / "target" / "debug" / "premium-discount-app.exe"
        ).is_file(),
        "osworld_local_desktop_exe": (
            parent
            / "premium-discount"
            / "target"
            / "debug"
            / "premium-discount-desktop.exe"
        ).is_file(),
        "osworld_local_model_dir": DEFAULT_MODEL.is_dir(),
        "osworld_local_mock_server": (
            parent / "premium-discount" / "apps" / "core" / "tests" / "e2e" / "mock_server.py"
        ).is_file(),
        "osworld_local_ui_e2e": (
            parent / "premium-discount" / "apps" / "core" / "tests" / "e2e" / "ui_e2e.mjs"
        ).is_file(),
        "node_path": DEFAULT_NODE_PATH.is_dir(),
        "python3_shim_dir": DEFAULT_PYTHON3_DIR.is_dir(),
        "pythonhome": DEFAULT_PYTHONHOME.is_dir(),
        "minecraft_recorder_script": (root / MINECRAFT_SCRIPT).is_file(),
        "minecraft_seed_reports_dir": (root / "ledger" / "minecraft_like_seeds").is_dir(),
    }


def _command_plan() -> dict[str, list[list[str]]]:
    return {
        "osworld-v21": [[sys.executable, OSWORLD_V21_SCRIPT, "--json"]],
        "osworld-local": [[sys.executable, script] for script in OSWORLD_LOCAL_SCRIPTS],
        "minecraft": [[sys.executable, MINECRAFT_SCRIPT, "--print-only"]],
    }


def _run_command(
    cmd: list[str], root: Path, timeout: float
) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "src")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    started = time.monotonic()
    try:
        completed = subprocess.run(
            cmd,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "cmd": cmd,
            "exit_code": None,
            "elapsed_s": round(time.monotonic() - started, 1),
            "error": f"timeout after {timeout}s",
        }
    except OSError as exc:
        return {
            "cmd": cmd,
            "exit_code": None,
            "elapsed_s": round(time.monotonic() - started, 1),
            "error": f"{type(exc).__name__}: {exc}",
        }
    elapsed = round(time.monotonic() - started, 1)
    payload = None
    parse_error = None
    try:
        payload = json.loads(completed.stdout)
    except (json.JSONDecodeError, TypeError) as exc:
        parse_error = str(exc)
    return {
        "cmd": cmd,
        "exit_code": completed.returncode,
        "elapsed_s": elapsed,
        "payload": payload,
        "parse_error": parse_error,
        "stderr_tail": (completed.stderr or "")[-600:],
    }


def _plan_track(name: str, root: Path, recorded: dict[str, Any]) -> dict[str, Any]:
    commands = _command_plan()[name]
    return {
        "name": name,
        "executed": False,
        "ok": None,
        "official": False,
        "official_score": None,
        "non_official": True,
        "planned_commands": commands,
        "recorded": recorded,
        "notes": [
            "plan mode: no subprocess, GPU, browser, or app process was started"
        ],
    }


def run_osworld_v21_track(*, execute: bool, root: Path, timeout: float) -> dict[str, Any]:
    recorded = validate_recorded_osworld_v21(root)
    if not execute:
        return _plan_track("osworld-v21", root, recorded)
    cmd = [sys.executable, OSWORLD_V21_SCRIPT, "--json"]
    result = _run_command(cmd, root, timeout)
    payload = result.get("payload") or {}
    checks = payload.get("scenarios") or []
    ok = bool(
        result.get("exit_code") == 0
        and payload.get("all_passed") is True
        and payload.get("scenario_count") == 9
        and payload.get("passed_count") == 9
        and payload.get("failed_count") == 0
        and payload.get("official") is False
        and payload.get("official_score") is None
    )
    return {
        "name": "osworld-v21",
        "executed": True,
        "ok": ok,
        "official": False,
        "official_score": None,
        "non_official": True,
        "exit_code": result.get("exit_code"),
        "elapsed_s": result.get("elapsed_s"),
        "run_id": payload.get("run_id"),
        "scenario_count": payload.get("scenario_count"),
        "passed_count": payload.get("passed_count"),
        "failed_count": payload.get("failed_count"),
        "scenarios": [
            {
                "scenario_id": row.get("scenario_id"),
                "status": row.get("status"),
                "checks": f"{row.get('checks_passed')}/{row.get('checks_total')}",
            }
            for row in checks
        ],
        "parse_error": result.get("parse_error"),
        "error": result.get("error"),
        "stderr_tail": result.get("stderr_tail"),
        "recorded_after_run": validate_recorded_osworld_v21(root),
        "notes": [
            "OSWorld v2.1 LOCAL scenarios only; NOT the official VM benchmark; official=false, official_score=null"
        ],
    }


def run_osworld_local_track(*, execute: bool, root: Path, timeout: float) -> dict[str, Any]:
    recorded = validate_recorded_osworld_local(root)
    if not execute:
        return _plan_track("osworld-local", root, recorded)
    scenarios: list[dict[str, Any]] = []
    checks_passed = 0
    checks_total = 0
    for script in OSWORLD_LOCAL_SCRIPTS:
        result = _run_command([sys.executable, script], root, timeout)
        payload = result.get("payload") or {}
        checks = (payload.get("details") or {}).get("checks") or []
        ok = bool(
            result.get("exit_code") == 0
            and payload.get("status") == "passed"
            and payload.get("official") is False
            and payload.get("scoring_mode") == "internal_scenario"
            and checks
            and all(c.get("ok") for c in checks)
        )
        passed_count = sum(1 for c in checks if c.get("ok"))
        checks_passed += passed_count
        checks_total += len(checks)
        details = payload.get("details") or {}
        scenarios.append(
            {
                "task_id": payload.get("task_id"),
                "script": script,
                "run_id": payload.get("run_id"),
                "status": payload.get("status"),
                "exit_code": result.get("exit_code"),
                "elapsed_s": result.get("elapsed_s"),
                "ok": ok,
                "official": payload.get("official"),
                "checks_passed": passed_count,
                "checks_total": len(checks),
                "failed_check": details.get("failed_check"),
                "exception": details.get("exception"),
                "parse_error": result.get("parse_error"),
                "error": result.get("error"),
                "stderr_tail": result.get("stderr_tail"),
            }
        )
    passed = [s for s in scenarios if s.get("ok")]
    return {
        "name": "osworld-local",
        "executed": True,
        "ok": len(passed) == 7,
        "official": False,
        "official_score": None,
        "non_official": True,
        "passed_count": len(passed),
        "total_count": 7,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "scenarios": scenarios,
        "recorded_after_run": validate_recorded_osworld_local(root),
        "notes": [
            "OSWorld-local OSWL-01..07 sequential on Windows with default CUDA device; NOT official OSWorld"
        ],
    }


def run_minecraft_track(*, execute: bool, root: Path, timeout: float) -> dict[str, Any]:
    recorded = validate_recorded_minecraft(root)
    if not execute:
        return _plan_track("minecraft", root, recorded)
    cmd = [sys.executable, MINECRAFT_SCRIPT, "--print-only"]
    result = _run_command(cmd, root, timeout)
    payload = result.get("payload") or {}
    sweep = payload.get("seed_sweep") or {}
    metrics = payload.get("metrics") or {}
    ok = bool(
        result.get("exit_code") == 0
        and payload.get("profile") == "minecraft_like"
        and payload.get("interface_mode") == "api_assisted"
        and payload.get("official_leaderboard") is False
        and payload.get("official_score") is None
        and metrics.get("milestones_reached") == 13
        and metrics.get("ladder_len") == 13
        and metrics.get("supported_rungs") == 13
        and metrics.get("score_pct") == 100.0
        and sweep.get("count") == 30
        and sweep.get("seeds") == list(range(1, 31))
        and sweep.get("all_reached_13") is True
        and sweep.get("unique_state_hashes") == 30
    )
    return {
        "name": "minecraft",
        "executed": True,
        "ok": ok,
        "official": False,
        "official_score": None,
        "non_official": True,
        "exit_code": result.get("exit_code"),
        "elapsed_s": result.get("elapsed_s"),
        "run_id": payload.get("run_id"),
        "profile": payload.get("profile"),
        "interface_mode": payload.get("interface_mode"),
        "state": payload.get("state"),
        "official_leaderboard": payload.get("official_leaderboard"),
        "official_score": payload.get("official_score"),
        "metrics": metrics,
        "seed_sweep": {k: v for k, v in sweep.items() if k != "seeds"},
        "seeds": sweep.get("seeds"),
        "unsupported_rungs": payload.get("unsupported_rungs"),
        "parse_error": result.get("parse_error"),
        "error": result.get("error"),
        "stderr_tail": result.get("stderr_tail"),
        "recorded_after_run": validate_recorded_minecraft(root),
        "notes": [
            "Minecraft sandbox-game minecraft_like LOCAL simulator baseline; NOT official CUA-bench Game score"
        ],
    }


def build_plan(root: Path = ROOT) -> dict[str, Any]:
    report = _base_report(root)
    report.update(
        mode="plan",
        executed=False,
        ok=None,
        static_checks=_static_checks(root),
        tracks=[
            run_osworld_v21_track(execute=False, root=root, timeout=0),
            run_osworld_local_track(execute=False, root=root, timeout=0),
            run_minecraft_track(execute=False, root=root, timeout=0),
        ],
        blockers=[],
        notes=[
            "plan mode is side-effect free: no GPU, subprocess, browser, or app process was started; pass --execute to run"
        ],
    )
    return report


def run_execute(
    root: Path = ROOT,
    *,
    selected: list[str] | None = None,
    timeout: float = 900.0,
) -> dict[str, Any]:
    names = [name for name in TRACKS if not selected or name in selected]
    runners = {
        "osworld-v21": run_osworld_v21_track,
        "osworld-local": run_osworld_local_track,
        "minecraft": run_minecraft_track,
    }
    tracks = [runners[name](execute=True, root=root, timeout=timeout) for name in names]
    blockers: list[str] = []
    for track in tracks:
        if not track.get("ok"):
            blockers.append(f"{track['name']} failed")
            for scenario in track.get("scenarios") or []:
                if not scenario.get("ok"):
                    detail = (
                        scenario.get("failed_check")
                        or scenario.get("exception")
                        or scenario.get("error")
                        or scenario.get("parse_error")
                        or scenario.get("status")
                    )
                    blockers.append(
                        f"{track['name']}:{scenario.get('task_id') or scenario.get('script')}: {detail}"
                    )
    report = _base_report(root)
    report.update(
        mode="execute",
        executed=True,
        ok=bool(tracks and all(t.get("ok") for t in tracks) and not blockers),
        tracks=tracks,
        blockers=blockers,
        notes=[
            "tracks ran strictly sequentially, one subprocess at a time; default CUDA device for OSWorld-local; no --device cpu"
        ],
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="opt in to running the local non-official tracks sequentially",
    )
    parser.add_argument(
        "--track",
        action="append",
        choices=TRACKS,
        help="limit execution to a track (repeatable); default all three",
    )
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args(argv)

    if args.execute:
        report = run_execute(selected=args.track, timeout=args.timeout)
    else:
        report = build_plan()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    if args.execute:
        return 0 if report.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
