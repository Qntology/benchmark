#!/usr/bin/env python3
"""Run OSWorld v2.1 local scenarios (public showcase + task manifest).

NOT the official OSWorld v2.1 VM benchmark.  See
``src/benchloop/osworld_v21_local.py`` and
``docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.osworld_v21_local import (  # noqa: E402
    build_scenario_document,
    read_local_runs,
    run_local_scenarios,
    write_local_scenarios,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--scenario", action="append", help="run only this scenario id")
    args = parser.parse_args()

    if args.show_last:
        runs = read_local_runs()
        if not runs:
            print("no OSWorld v2.1 local runs yet")
            return 1
        record = runs[-1]
    else:
        write_local_scenarios(build_scenario_document())
        record = run_local_scenarios(scenario_ids=args.scenario)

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
            f"  {row['scenario_id']} {row['kind']:<26} "
            f"checks={row['checks_passed']}/{row['checks_total']} {row['status']}"
        )
    return 0 if record["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())