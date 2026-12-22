#!/usr/bin/env python3
"""Record the LOCAL minecraft_like Sim Sandbox ladder baseline.

Reads the per-seed JSON reports written by

    cargo run --offline -p sandbox-game --example ladder_baseline -- --seed N --out ...

(``ledger/minecraft_like_seeds/seed_*.json`` and the default seed report
``ledger/minecraft_like_seed_20261222.json``), validates them, and appends one
aggregate record to ``ledger/minecraft_local_runs.jsonl``.

This is a LOCAL simulator baseline (api_assisted, sandbox-game minecraft_like).
It is NOT an official CUA-bench Game score: ``official_leaderboard`` is false and
``official_score`` is null. The #1 target is the 2026-12-22 corrected CUA-bench
Game TASK: MINECRAFT value (30.00%, three-way tie).
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEEDS_DIR = ROOT / "ledger" / "minecraft_like_seeds"
DEFAULT_REPORT = ROOT / "ledger" / "minecraft_like_seed_20261222.json"
LEDGER = ROOT / "ledger" / "minecraft_local_runs.jsonl"
TARGET_PATH = ROOT / "contracts" / "leaderboard_targets_v1.json"

REQUIRED_RUNGS = [
    "log",
    "crafting_table",
    "wooden_pickaxe",
    "cobblestone",
    "stone_pickaxe",
    "furnace",
    "iron_ore",
    "iron_ingot",
]
UNSUPPORTED_RUNGS = ["kill_hostile_mob", "flint_and_steel", "obsidian", "portal", "enter_nether"]


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_report(report: dict) -> None:
    if report.get("profile") != "minecraft_like":
        raise SystemExit(f"{report.get('seed')}: not a minecraft_like report")
    if report.get("official_leaderboard") is not False or report.get("official_score") is not None:
        raise SystemExit(f"{report.get('seed')}: a local sim report must not claim an official score")
    if report.get("ladder_len") != 13 or report.get("supported_rungs") != 8:
        raise SystemExit(f"{report.get('seed')}: unexpected ladder shape")
    if report.get("milestones_reached") != 8:
        raise SystemExit(f"{report.get('seed')}: reached {report.get('milestones_reached')} rungs, expected 8")
    expected = 8 * 100.0 / 13.0
    if abs(float(report.get("score_pct", 0.0)) - expected) > 1e-9:
        raise SystemExit(f"{report.get('seed')}: unexpected score_pct {report.get('score_pct')}")
    reached = [r["id"] for r in report["rungs"] if r.get("reached")]
    if reached != REQUIRED_RUNGS:
        raise SystemExit(f"{report.get('seed')}: reached rungs {reached}")
    for rung in report["rungs"]:
        if rung["id"] in UNSUPPORTED_RUNGS and (rung["supported"] or rung["reached"]):
            raise SystemExit(f"{report.get('seed')}: unsupported rung {rung['id']} claimed")
    if not report.get("state_hash") or len(report["state_hash"]) != 64:
        raise SystemExit(f"{report.get('seed')}: missing 64-hex state hash")
    if "command_allowed=false" not in report.get("audit_command_probe", []):
        raise SystemExit(f"{report.get('seed')}: command probe was not audited")


def build_record(seeds_dir: Path, default_report: Path) -> dict:
    seed_files = sorted(seeds_dir.glob("seed_*.json"), key=lambda p: int(p.stem.split("_")[-1]))
    if not seed_files:
        raise SystemExit(f"no seed reports in {seeds_dir}")
    reports = [_load(p) for p in seed_files]
    for report in reports:
        _validate_report(report)
    default = _load(default_report)
    _validate_report(default)

    seeds = [int(r["seed"]) for r in reports]
    if seeds != list(range(1, 31)):
        raise SystemExit(f"expected seeds 1..30, got {seeds[:5]}...{seeds[-3:]}")
    hashes = [r["state_hash"] for r in reports]
    if len(set(hashes)) != len(hashes):
        raise SystemExit("state hashes are not unique across the 30 seeds")

    targets = _load(TARGET_PATH)["suites"]["minecraft"]
    target = float(targets["leader"]["value"])
    metrics = {
        "milestones_reached": 8,
        "ladder_len": 13,
        "supported_rungs": 8,
        "score_pct": 8 * 100.0 / 13.0,
    }
    now = datetime.now(timezone.utc)
    return {
        "run_id": "mclike-local-" + now.strftime("%Y%m%dT%H%M%S"),
        "created_at": now.isoformat(),
        "suite": "minecraft",
        "track": "local_minecraft_like_sim_baseline",
        "profile": "minecraft_like",
        "interface_mode": "api_assisted",
        "simulator": "louis-vision/apps/vision/crates/sandbox-game (sandbox-game minecraft_like profile)",
        "state": "local_sim_target_met_not_official",
        "official_leaderboard": False,
        "official_score": None,
        "target_met_on_local_sim": metrics["score_pct"] >= target,
        "leaderboard_target": {
            "metric": targets["primary_metric"],
            "value": target,
            "leader": targets["leader"]["name"],
            "tied_with": targets["leader"].get("tied_with", []),
            "source_url": targets.get("leaderboard_url"),
            "retrieved_at": targets.get("retrieved_at"),
        },
        "metrics": metrics,
        "seed_sweep": {
            "seeds": seeds,
            "count": len(seeds),
            "all_reached_8": all(r["milestones_reached"] == 8 for r in reports),
            "unique_state_hashes": len(set(hashes)),
            "actions_min": min(r["actions"] for r in reports),
            "actions_max": max(r["actions"] for r in reports),
            "actions_mean": round(statistics.mean(r["actions"] for r in reports), 3),
            "ticks": sorted({r["tick"] for r in reports}),
            "reports_dir": "ledger/minecraft_like_seeds",
        },
        "default_seed": {
            "seed": default["seed"],
            "actions": default["actions"],
            "tick": default["tick"],
            "events": default["events"],
            "state_hash": default["state_hash"],
            "report": "ledger/minecraft_like_seed_20261222.json",
        },
        "unsupported_rungs": UNSUPPORTED_RUNGS,
        "caveats": [
            "LOCAL sandbox-game minecraft_like simulator baseline, api_assisted (reads the oracle block map); NOT vision_only and NOT an official CUA-bench Game trial.",
            "Score is the ordered-prefix fraction of the public 13-rung ladder: 8 supported rungs / 13 = 61.54%.",
            "Rungs 9..13 (kill a hostile mob, flint and steel, obsidian, portal, enter the Nether) are unsupported and never pay.",
            "official_leaderboard=false and official_score=null: the official CUA-bench Game trial + native grader has not been run.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds-dir", type=Path, default=SEEDS_DIR)
    parser.add_argument("--default-report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    parser.add_argument("--print-only", action="store_true")
    args = parser.parse_args(argv)

    record = build_record(args.seeds_dir, args.default_report)
    if not args.print_only:
        args.ledger.parent.mkdir(parents=True, exist_ok=True)
        with args.ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
