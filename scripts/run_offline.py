#!/usr/bin/env python3
"""Run an app on a scenario without network and without the keys of helper models, and keep its log.

    python scripts/run_offline.py --log run.log --set LOGIS_SYNTH_PLAN=plan.jsonl -- program.exe --ignored run_plan
    python scripts/run_offline.py --log run.log --resume -- program.exe ...      # goes on in the same log
    python scripts/run_offline.py --log run.log --repo CHECKOUT -- program.exe   # refuses a program without the latest changes
    python scripts/run_offline.py --log run.log --repo CHECKOUT --answers program.exe -- python scripts/run_passages.py run program.exe …   # a script asks it
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import scenario_run  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="environment of the program")
    parser.add_argument("--cwd", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--repo", type=Path, help="refuse a program that is older than the changed sources of this checkout")
    parser.add_argument("--answers", default="", help="the program of the project that answers, when the command is a script")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    try:
        code = scenario_run.run(args.command, args.log, env=dict(pair.split("=", 1) for pair in args.set), cwd=args.cwd, resume=args.resume, repo=args.repo, answers=args.answers)
    except ValueError as error:
        print(f"{error}\nSTOP")
        return 1
    print(f"exit {code}, log {args.log}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
