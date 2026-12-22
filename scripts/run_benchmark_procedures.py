#!/usr/bin/env python3
"""Run the sequential benchmark procedure preconditions for all suites.

Order: mind2web2 -> online-mind2web -> osworld-v2.1 -> osworld-local -> minecraft.
Appends one record to ledger/procedure_runs.jsonl.  It never invents a score:
blocked suites say why (gated dataset / missing key / VM-only / not_claimed).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.procedure import read_procedure_runs, run_all_procedures  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-last", action="store_true", help="print the last record without running")
    parser.add_argument("--json", action="store_true", help="print the full record JSON")
    args = parser.parse_args()

    if args.show_last:
        runs = read_procedure_runs()
        if not runs:
            print("no procedure runs yet")
            return 1
        record = runs[-1]
    else:
        record = run_all_procedures()

    if args.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    print(
        f"run_id={record['run_id']} nn_registry_ok={record['nn_registry_ok']} "
        f"all_local_tracks_passed={record.get('all_local_tracks_passed')}"
    )
    for suite in record["suites"]:
        reason = suite.get("blocked_reason") or ""
        print(f"  {suite['suite']:<16} order={suite['order']} outcome={suite['outcome']:<12} {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
