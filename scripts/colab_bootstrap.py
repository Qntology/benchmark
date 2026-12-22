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
    parser.add_argument(
        "--patch",
        action="append",
        default=[],
        type=Path,
        help="compatible overlay .patch applied to work overlay only (repeatable)",
    )
    parser.add_argument(
        "--patch-reason",
        default=None,
        help="reason recorded for --patch entries",
    )
    parser.add_argument(
        "--allow-clean-worktree",
        action="store_true",
        help="explicitly reset/clean a dirty target checkout (off by default)",
    )
    parser.add_argument("--judge-model", default=None)
    parser.add_argument(
        "--dataset-revision",
        default=None,
        help="explicit pinned dataset revision (Online-Mind2Web; never invented)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    patches = [
        {"path": path, "reason": args.patch_reason or f"compatible overlay patch: {path.name}"}
        for path in args.patch
    ]
    result = bootstrap(
        args.suite,
        run_id=args.run_id,
        work_root=args.work_root,
        drive_root=args.drive_root,
        execute=args.execute,
        patches=patches,
        judge_model=args.judge_model,
        allow_clean_worktree=args.allow_clean_worktree,
        dataset_revision=args.dataset_revision,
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