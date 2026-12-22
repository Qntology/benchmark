#!/usr/bin/env python3
"""Local deterministic task scoring (no AI API) over the official 430 task items.

NOT an official leaderboard score: see docs/LOCAL_DETERMINISTIC_SCORING.md and
docs/SCORING_POLICY.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.local_deterministic import (  # noqa: E402
    read_deterministic_scores,
    run_all_deterministic_scores,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.show_last:
        rows = read_deterministic_scores()[-4:]
        if not rows:
            print("no deterministic score records yet")
            return 1
    else:
        rows = run_all_deterministic_scores()["suites"]

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    for row in rows:
        tier = row.get("scoring_tier", "L1_SPEC_AUDIT(legacy)")
        schema_complete = row.get("schema_complete", row.get("qualified"))
        comparison = row.get("leaderboard_comparison_allowed", True)
        print(
            f"{row['suite']:<16} local_deterministic_score={row['local_deterministic_score']:<6} "
            f"tier={tier} schema_complete={schema_complete} "
            f"leaderboard_comparison_allowed={comparison} "
            f"checkpoints={row['checkpoints_passed']}/{row['checkpoints_total']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
