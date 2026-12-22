#!/usr/bin/env python3
"""Run non-official OSWorld v2.1 local scenarios on Colab/Linux (plan-first).

This is NOT official OSWorld v2.1 and NOT a full official task run.  It runs
the pure-Python local showcase analogs from ``benchloop.osworld_v21_local``
(no VM/KVM/Docker/network) and always reports ``official=false``,
``official_score=null``, ``scoring_mode=internal_scenario`` with no
leaderboard comparison.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.nonofficial import run_osworld_local  # noqa: E402


def _print_human(result: dict) -> None:
    print(
        "NON-OFFICIAL OSWorld v2.1 local scenarios "
        "(NOT official OSWorld; NOT a full official task run)"
    )
    print(
        f"official={json.dumps(result.get('official'))} "
        f"official_score={json.dumps(result.get('official_score'))} "
        f"scoring_mode={result.get('scoring_mode')} "
        f"leaderboard_comparison={json.dumps(result.get('leaderboard_comparison'))}"
    )
    print(
        f"executed={json.dumps(result.get('executed'))} "
        f"blocked={json.dumps(result.get('blocked'))} "
        f"ok={json.dumps(result.get('ok'))} "
        f"run_id={result.get('run_id')} scenarios={result.get('scenario_count')}"
    )
    if not result.get("executed"):
        plan = result.get("plan") or {}
        print(f"plan_only=true pass --execute to run {plan.get('scenario_count')} local scenarios")
        print(f"evidence_dir={plan.get('evidence_dir')}")
        print(f"ledger_log={plan.get('ledger_log')}")
        print(f"task_results_ledger={plan.get('task_results_ledger')}")
        print(
            "scope=local public showcase analogs + task-hash integrity; "
            "no VM/KVM/Docker/network; OSWL-07 Windows/Tauri-only is not part of this target"
        )
        for row in result.get("scenarios", []):
            print(
                f"  {row['scenario_id']} {row['kind']:<26} "
                f"showcase={row.get('showcase_task_id')}"
            )
    else:
        print(
            f"passed={result.get('passed_count')} failed={result.get('failed_count')} "
            f"all_passed={result.get('all_passed')} evidence_dir={result.get('evidence_dir')}"
        )
        if result.get("blocked"):
            print(f"blocked_reason={result.get('reason')}")
        for row in result.get("scenarios", []):
            print(
                f"  {row.get('scenario_id')} {row.get('kind', ''):<26} "
                f"checks={row.get('checks_passed')}/{row.get('checks_total')} "
                f"{row.get('status')}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        default=False,
        help="actually run the local scenarios (default: plan only)",
    )
    parser.add_argument("--run-id", default=None)
    parser.add_argument(
        "--scenario",
        action="append",
        default=None,
        help="run only this OSWorld v2.1 local scenario id (repeatable)",
    )
    parser.add_argument(
        "--no-ledger",
        action="store_true",
        help="do not append repo-local ledger rows (evidence files are still written)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = run_osworld_local(
        execute=args.execute,
        run_id=args.run_id,
        scenario_ids=args.scenario,
        write_ledger=not args.no_ledger,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    if result.get("blocked"):
        return 1
    if args.execute and not result.get("all_passed"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
