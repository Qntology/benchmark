#!/usr/bin/env python3
"""Count which of the odd questions logis-center reads for what they say (src/benchloop/odd_questions.py).

    python scripts/count_odd_questions.py RUN.log
    python scripts/count_odd_questions.py --plan PLAN.jsonl      # the questions, to be asked of a store that is filled
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import odd_questions, scenario_run  # noqa: E402
from benchloop.evidence import fails  # noqa: E402
from benchloop.search_world import by_question  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log", type=Path, nargs="?")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--read", action="store_true", help="show how the wrong ones were read")
    args = parser.parse_args()
    if args.plan:
        odd_questions.plan(args.plan)
    if not args.log:
        return 0
    log = args.log.read_text(encoding="utf-8", errors="replace")
    if doubt := scenario_run.doubt(log):
        print(f"{doubt}\nSTOP")
        return 1
    found = odd_questions.judge(log)
    print(f"STAGE 질의 나누기: {sum(found.values())} of {len(found)} odd questions are read for what they say of time and of the kind of record")
    print(fails("질의 나누기", [name for name, right in found.items() if not right]))
    if args.read:
        logs = by_question(log)
        for at, (_, question, right, _) in enumerate(odd_questions.QUESTIONS):
            if not found[f"{question}: time"]:
                print(f"  {question} | read {sorted(odd_questions.readings(logs.get(odd_questions.name(at), '')))} | right {right}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
