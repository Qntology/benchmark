#!/usr/bin/env python3
"""Whose loss is it? Scores of the same items in several ways, and which way each item was given to.

    python scripts/weigh_ways.py main=a.json whole=b.json --chosen main              # one way for all
    python scripts/weigh_ways.py main=a.json whole=b.json --chosen choice.json       # item -> way
    ... --by situation.json                                                          # item -> what can be seen of it: which way suits whom

Every file holds item -> score. The names of the items stay on this machine: a leg is handed down as a kind of failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import relay, ways  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def read(file: str) -> dict:
    return json.loads(Path(file).read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scores", nargs="+", metavar="WAY=FILE")
    parser.add_argument("--chosen", required=True, help="the way of all items, or a file with the way of every item")
    parser.add_argument("--by", help="a file with a situation for every item")
    args = parser.parse_args()
    scores = {name: read(file) for name, _, file in (item.partition("=") for item in args.scores)}
    chosen = args.chosen if args.chosen in scores else read(args.chosen)
    try:
        found = ways.weigh(scores, chosen)
        print("\n".join(ways.lines(found, relay.CHOOSE, fails(relay.CHOOSE, found["wrong"]))))
        for situation in sorted(set(read(args.by).values())) if args.by else []:
            mine = {case for case, name in read(args.by).items() if name == situation}
            part = {way: {case: score for case, score in row.items() if case in mine} for way, row in scores.items()}
            own = ways.weigh(part, chosen if isinstance(chosen, str) else {case: way for case, way in chosen.items() if case in mine})
            print(f"  {situation}: {own['items']} items, best single {own['best_single']} {own['ways'][own['best_single']]:.4f}, chosen {own['chosen']:.4f}, perfect {own['perfect']:.4f}")
    except ValueError as error:
        print(f"{error}\nSTOP")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
