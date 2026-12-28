#!/usr/bin/env python3
"""Screens and what a sentence names on them, asked of louis-vision's own app: the drawn world of louis-vision.find, and benchmark.screenspot.

    python scripts/run_screens.py draw FOLDER [--seed N]                       # screens of ours: items.jsonl with the truth, asked.jsonl without it
    python scripts/run_screens.py ask ITEMS.jsonl PICTURES ASKED.jsonl          # without the boxes
    python scripts/run_offline.py --repo LOUIS_VISION --log RUN.log -- locate_screens.exe MODEL_DIR HEAD_DIR ASKED.jsonl BESIDE.jsonl FOUND.jsonl screen560 tokens560
    python scripts/run_screens.py count ITEMS.jsonl FOUND.jsonl [--pieces app] [--run RUN.log] [--scores OUT.json]

ScreenSpot is for evaluation only: the card of the set says that it is not for training. The names of the sentences and the pictures stay on this machine.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import find_world, screen_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def rows(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["draw", "ask", "count"])
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--pieces", default="app")
    parser.add_argument("--run", type=Path, help="the log of the run: what the program says of itself goes into the evidence")
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--seed", type=int, default=20261227)
    args = parser.parse_args()
    if args.what == "draw":
        folder = args.files[0]
        drawn = find_world.items(folder, args.seed)
        find_world.write(drawn, folder / "items.jsonl")
        find_world.write(screen_world.ask(drawn, folder.as_posix()), folder / "asked.jsonl")
        print(f"{len(drawn)} sentences on {len({row['img'] for row in drawn})} screens")
        return 0
    items = rows(args.files[0])
    if args.what == "ask":
        args.files[2].write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in screen_world.ask(items, args.files[1].as_posix())), encoding="utf-8")
        print(f"{len(items)} sentences")
        return 0
    if args.run:
        print("\n".join(line for line in args.run.read_text(encoding="utf-8", errors="replace").splitlines() if line.startswith("SCREENS ")))
    legs = screen_world.by_leg(items, rows(args.files[1]), args.pieces)
    for leg, checks in legs.items():
        print(f"STAGE {leg}: {sum(checks.values())} of {len(checks)} {screen_world.LEGS[leg]}")
        print(fails(leg, [f"sentence {name}" for name, ok in checks.items() if not ok]))
    hits = legs["자리 정하기"]
    print(f"SCORE {args.pieces}: {sum(hits.values()) / len(hits):.4f} of {len(hits)} sentences; a point anywhere would hit {screen_world.by_chance(items):.4f}")
    for key in ("type", "source"):
        for value in sorted({item[key] for item in items}):
            mine = [str(item["id"]) for item in items if item[key] == value]
            print(f"  {value}: {len(mine)} sentences, " + ", ".join(f"{leg} {sum(checks[name] for name in mine) / len(mine):.3f}" for leg, checks in legs.items()))
    if args.scores:
        args.scores.write_text(json.dumps({name: float(ok) for name, ok in hits.items()}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
