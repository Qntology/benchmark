#!/usr/bin/env python3
"""Append one #1-target leaderboard loop record per suite (README order).

Targets live in contracts/leaderboard_targets_v1.json (2026-12-21 snapshot).
Our official score is read from ledger/task_results.jsonl; a suite without one
gets state=no_official_score (not zero).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.leaderboard import (  # noqa: E402
    append_leaderboard_loops,
    read_leaderboard_loops,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.show_last:
        records = read_leaderboard_loops()
        if not records:
            print("no leaderboard loop records yet")
            return 1
        records = records[-4:]
    else:
        records = append_leaderboard_loops()

    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
        return 0

    for record in records:
        print(
            f"{record['loop_id']:<24} target={record['target_value']:<8} "
            f"our_best={record['our_best']} state={record['state']} "
            f"next_lever={record['next_lever']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
