#!/usr/bin/env python3
"""Create a resumable Colab run directory and manifest (no clone by default)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.bootstrap import bootstrap  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=["mind2web2", "online-mind2web"])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--work-root", type=Path, default=Path("/content/work"))
    parser.add_argument(
        "--drive-root", type=Path, default=Path("/content/drive/MyDrive/benchmark-runs")
    )
    parser.add_argument(
        "--execute", action="store_true", help="actually git clone/checkout upstream"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    result = bootstrap(
        args.suite,
        run_id=args.run_id,
        work_root=args.work_root,
        drive_root=args.drive_root,
        execute=args.execute,
    )
    if args.json:
        print(
            json.dumps(
                {"plan": result["plan"], "manifest": result["manifest"]},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"run_dir={result['plan']['run_dir']}")
        print(f"checkout={result['plan']['checkout']}")
        print(f"track={result['manifest']['track']} official_score={result['manifest']['official_score']}")
        if not args.execute:
            print("plan only; pass --execute to clone/checkout upstream")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())