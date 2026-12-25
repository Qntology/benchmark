#!/usr/bin/env python3
"""louis-vision's player in worlds that the app makes: play them, then count what it saw and how far it got.

    python scripts/run_offline.py --log RUN.log --set COLUMN_READER=… --set GEMMA2_DIR=… -- python scripts/run_play_world.py run PROGRAM GAMES.jsonl --first 900001 --count 16
    python scripts/run_play_world.py count GAMES.jsonl RUN.log [--by terrain]

PROGRAM is the runtime without a window (``cargo build -p sandbox-runtime --bin lines``). It gets the commands of the app's screen.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import play_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

STAGES = {"칸 알아보기": ("blocks", "blocks within 5 m were read as what they are, none was invented"),
          "몹 보기": ("mobs", "mobs within 7 m were seen in their place, none was invented"),
          "땅 높이 읽기": ("ground", "columns within 5 m have the right level"),
          "계획하고 움직이기": ("rungs", "rungs of the ladder were reached without asking the world{again}")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "count"])
    parser.add_argument("files", type=Path, nargs=2, help="run: PROGRAM GAMES, count: GAMES RUN.log")
    parser.add_argument("--first", type=int, default=900001)
    parser.add_argument("--count", type=int, default=16)
    parser.add_argument("--ticks", type=int, default=6000)
    parser.add_argument("--by", choices=["terrain", "size"])
    args = parser.parse_args()
    if args.what == "run":
        app = play_world.App(args.files[0], os.environ)
        with args.files[1].open("w", encoding="utf-8") as out:
            for game in play_world.play(app, play_world.worlds(args.first, args.count), args.ticks):
                out.write(json.dumps(game, ensure_ascii=False) + "\n")
                out.flush()
                if not game["reply"].get("ok"):  # an app that cannot play says so itself
                    print("game_play", json.dumps(game["reply"], ensure_ascii=False)[:300], flush=True)
        app.close()
        print("PLAY_WORLD_END")
        return 0
    games = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    log = args.files[1].read_text(encoding="utf-8", errors="replace")
    own = [game for game in games if not game.get("again")]
    results = [game["reply"].get("result") or {} for game in own]
    ends = [((result["agent"].get("stop") or {}).get("stop") or "nothing, the ladder was climbed") if result else "could not play" for result in results]
    print(f"{len(own)} worlds, eyes {dict(Counter(result.get('eyes', 'none') for result in results))}, {sum(game['seconds'] for game in games):.0f} s, stopped by {dict(Counter(ends))}")
    failed: list[str] = []
    found = play_world.judge(games, log, failed)
    for stage, (part, means) in STAGES.items():
        right, total = found[part]
        print(f"STAGE {stage}: {right} of {total} {means.format(again=', and the first world is walked the same way again' if len(own) < len(games) else '')}")
        if part == "rungs":
            print(fails(stage, failed))
        if part in play_world.SEEN:  # where it walks decides what it sees, so every world is compared with itself
            print(f"EACH {stage}: " + " ".join(f"{game[part][0]}/{game[part][1]}" for game in play_world.looks(log)[:len(own)]))
    games = own
    if args.by:
        for group in sorted({game["world"][args.by] for game in games}):
            own = [game for game in games if game["world"][args.by] == group]
            reached = [(game["reply"].get("result") or {}).get("milestones_reached", 0) for game in own]
            print(f"  {group}: rungs {reached}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
