#!/usr/bin/env python3
"""Check a round card: plan (before changing a project), change, compare, decide.

    python scripts/check_round.py plan rounds/logis-center.pages-R038.json

Exit code 1 and a list of what is missing when the round may not go on.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.loop_state import World  # noqa: E402
from benchloop.round_card import PHASES, check, first_broken, measured_stages  # noqa: E402


def check_file(path: str | Path, phase: str, world: World | None = None) -> tuple[dict, list[str]]:
    card, world = json.loads(Path(path).read_text(encoding="utf-8")), world or World(ROOT)
    key = f"{card.get('project')}.{card.get('axis')}"
    if key not in world.axes:
        return card, [f"{key} is not an axis of the three projects; anything else is a model experiment and is not decided here"]
    return card, check(card, phase, axis=world.axes[key], ways=world.ways(key), repo=world.repo(key), base=world.base)


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in PHASES:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    world = World(ROOT)
    card, problems = check_file(sys.argv[2], sys.argv[1], world)
    key = f"{card.get('project')}.{card.get('axis')}"
    if key in world.axes:
        flow = world.axes[key]["flow"]
        print("first broken stage:", first_broken(flow, measured_stages(card.get("nn"), flow, ROOT, "nn")[0], world.ways(key)))
    for problem in problems:
        print("-", problem)
    print("STOP" if problems else "GO")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
