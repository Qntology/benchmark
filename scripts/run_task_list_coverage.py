#!/usr/bin/env python3
"""Write official task-list coverage (430 task items) to the ledger.

Not a score: records per-item instruction/rubric availability and local blockers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.task_list import (  # noqa: E402
    read_task_list_coverage,
    task_list_coverage,
    write_task_list_coverage,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.show_last:
        rows = read_task_list_coverage()
        if not rows:
            print("no task-list coverage records yet")
            return 1
        record = rows[-1]
    else:
        record = write_task_list_coverage()

    if args.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    for suite in record["suites"]:
        print(
            f"{suite['suite']:<16} tasks={suite['task_count']:<4} "
            f"instruction={suite['instruction_available']:<4} rubric={suite['rubric_available']:<4} "
            f"locally_runnable={suite['locally_runnable']:<3} rubric_nodes={suite['rubric_nodes_total']}"
        )
    totals = record["totals"]
    print(
        f"TOTAL tasks={totals['tasks']} instruction={totals['instruction_available']} "
        f"rubric={totals['rubric_available']} locally_runnable={totals['locally_runnable']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
