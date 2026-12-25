#!/usr/bin/env python3
"""Ask premium-discount's judge about worlds whose truth is known, and count by stage how often it is right.

    python scripts/run_judge_world.py --seed 20260501        # while developing
    python scripts/run_judge_world.py --seed <never used>    # to decide
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import judge, judge_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402
from benchloop.round_card import sha256  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=20260501)
    args = parser.parse_args()
    program = judge.program()
    print(f"judge {program} {sha256(program)[:12]}, seed {args.seed}")
    checks: dict[str, list[int]] = collections.OrderedDict()
    failed: dict[str, list[str]] = collections.defaultdict(list)
    # The worlds are drawn one after the other from one seed; only the judge works on several of them at once.
    drawn = list(judge_world.conditions(args.seed))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        judged = list(pool.map(lambda condition: judge.ask(condition[2], program), drawn))
    for (stage, what, _, right), answers in zip(drawn, judged, strict=True):
        ok = right(answers)
        count = checks.setdefault(stage, [0, 0])
        count[0] += ok
        count[1] += 1
        failed[stage] += [] if ok else [what]
        verdicts = collections.Counter(str(answer.get("verdict"))[:40] for answer in answers) if "verdict" in answers[0] and isinstance(answers[0]["verdict"], str) else ""
        print(f"  {'ok   ' if ok else 'WRONG'} {stage}: {what} {dict(verdicts) if verdicts else ''}")
    for stage, (passed, total) in checks.items():
        print(f"STAGE {stage}: {passed} of {total} conditions judged right")
        print(fails(stage, failed[stage]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
