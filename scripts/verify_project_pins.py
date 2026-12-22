#!/usr/bin/env python3
"""Verify benchmark contracts against the three Rust workspace pins.

Reads the actual repo HEADs and Cargo.toml git revisions, compares them with
``contracts/rust_pin_manifest_v1.json`` and reports drift.  It never changes a
pin; updating a pin is an explicit engineering decision.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.rust_pins import CONTRACT, DEFAULT_WORKSPACE, verify_pins  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    parser.add_argument("--contract", type=Path, default=CONTRACT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = verify_pins(args.workspace, args.contract)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for check in report["checks"]:
            print(f"{'OK' if check['ok'] else 'DRIFT'} {check['name']}: {check}")
        print(f"ok={report['ok']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())