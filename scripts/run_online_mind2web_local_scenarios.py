#!/usr/bin/env python3
"""Run the reviewed Online-Mind2Web public reference trajectories locally.

NOT an official score: no live website, no WebJudge, no gated trajectory.  See
``src/benchloop/online_local.py`` and
``docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.online_local import (  # noqa: E402
    build_scenarios,
    load_reference_trajectories,
    read_local_runs,
    run_local_scenarios,
    write_scenarios,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.show_last:
        runs = read_local_runs()
        if not runs:
            print("no online-mind2web local runs yet")
            return 1
        record = runs[-1]
    else:
        trajectories = load_reference_trajectories()
        write_scenarios(build_scenarios(trajectories))
        record = run_local_scenarios()

    if args.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    print(
        f"run_id={record['run_id']} scenarios={record['scenario_count']} "
        f"passed={record['passed_count']} failed={record['failed_count']} "
        f"score={record['score']} official={record['official']}"
    )
    for row in record["scenarios"]:
        print(
            f"  {row['task_id']} {row['difficulty']:<6} "
            f"steps={row['trajectory_steps']:<3} "
            f"checks={row['checks_passed']}/{row['checks_total']} {row['status']}"
        )
    return 0 if record["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())