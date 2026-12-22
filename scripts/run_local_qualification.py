#!/usr/bin/env python3
"""Evaluate local leaderboard qualification checks for all suites, in order.

NOT an official leaderboard score: see docs/SCORING_POLICY.md and
docs/LOCAL_SCORING_DESIGN.md.  Appends 4 records (one per suite) to
ledger/local_qualifications.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.local_scoring import (  # noqa: E402
    read_local_qualifications,
    run_all_qualifications,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.show_last:
        rows = read_local_qualifications()[-4:]
        if not rows:
            print("no local qualification records yet")
            return 1
    else:
        rows = run_all_qualifications()["suites"]

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    for row in rows:
        complete = row.get("precondition_complete", row.get("qualified"))
        comparison = row.get("leaderboard_comparison_allowed", True)
        print(
            f"{row['suite']:<16} local_score={row['local_qualification_score']:<6} "
            f"tier={row.get('scoring_tier', 'L0_PRECOND(legacy)')} "
            f"precondition_complete={complete} "
            f"leaderboard_comparison_allowed={comparison} "
            f"checks={row['checks_passed']}/{row['checks_total']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
