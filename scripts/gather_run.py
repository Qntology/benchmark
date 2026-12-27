#!/usr/bin/env python3
"""Write the log a card points to: the app's own words from its runs, and the counts made of them.

    python scripts/gather_run.py OUT.log AXIS --run RUN.log --count "scripts/count_lists.py LISTS.jsonl RUN.log" [--count …] [--tests CARGO_TEST.log …]
        [--card rounds/PROJECT.AXIS-R###.json --as nn_after]    # enters the counted stages in the card
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import evidence, loop_state  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("axis", help="project.axis or benchmark.name; its stages say what the app writes")
    parser.add_argument("--run", type=Path, action="append", default=[])
    parser.add_argument("--count", action="append", default=[], help="a counting script with its arguments; run now, its output is the evidence")
    parser.add_argument("--tests", type=Path, action="append", default=[], help="logs of cargo test")
    parser.add_argument("--card", type=Path)
    parser.add_argument("--as", dest="part", choices=["nn", "nn_after"], default="nn")
    args = parser.parse_args()
    project, _, axis = args.axis.partition(".")
    world = loop_state.World(ROOT)
    about = world.axes[args.axis]
    flow = about["flow"]
    changed = (json.loads(args.card.read_text(encoding="utf-8")).get("change") or {}) if args.card and args.card.is_file() else {}
    failed = evidence.gather(args.out, args.run, args.count, evidence.traces(flow), ROOT, args.tests, [*evidence.substitutes(flow), *about["answered_by"].values()], about.get("precision"), args.axis, changed.get("fires") or [])
    print(args.out.read_text(encoding="utf-8"))
    if args.card and not failed:
        card = json.loads(args.card.read_text(encoding="utf-8")) if args.card.is_file() else {"round": args.card.stem.rpartition("-")[2], "project": project, "axis": axis}
        blind = evidence.enter(card, args.part, args.out.as_posix(), args.out.read_text(encoding="utf-8"), flow)
        args.card.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"entered in {args.card}" + (f"; say in not_measured why nothing is known about {', '.join(blind)}" if blind else ""))
        for stage, (passed, total) in evidence.elsewhere(args.out.read_text(encoding="utf-8"), flow).items():
            whose = [key for key, one in world.children.items() if stage in [row["stage"] for row in one["flow"]]]
            print(f"{total - passed} of {total} checks fail at {stage}, which is no stage of {args.axis}: it belongs to {' or '.join(whose) or 'no axis'}. "
                  f"Hand them over, and say to whom in {args.part}.elsewhere of the card")
    for command in failed:
        print(f"STOP: {command} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
