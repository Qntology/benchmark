#!/usr/bin/env python3
"""louis-vision's player in matches of its own battleground: play them, then count what it sensed and what place it took.

    python scripts/run_offline.py --log RUN.log --repo LOUIS_VISION -- python scripts/run_battle_world.py run PROGRAM GAMES.jsonl --first 910001 --count 16
    python scripts/run_battle_world.py count GAMES.jsonl RUN.log
    … run PROGRAM TOLD.jsonl --told people,sounds      # diagnosis: which sense holds how much of the score. Never a score.

PROGRAM is the runtime without a window (``cargo build -p sandbox-runtime --bin lines``). It gets the commands of the app's screen.
The points are those of our own mode. They are not points of AUBG and cannot be set beside them.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import battle_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

STAGES = {"화면의 글자와 지도": ("signs", "signs of the screen (heading, health, kits, rounds, and place and zone on the open map) were read as they are"),
          "사람과 물건 보기": (("people", "things"), "people within 100 m and things within 25 m were seen in their place, none was invented"),
          "걸어갈 쪽 보기": ("open", "directions were known to be open or closed"),
          "소리 듣기": ("sounds", "foreign shots and steps were heard on their side, none was invented"),
          "길 찾아 가기": ("runs", "runs came as far as they were meant to"),
          "싸우고 살아남기": ("places", "points for the place were earned with its own senses{again}")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "count"])
    parser.add_argument("files", type=Path, nargs=2, help="run: PROGRAM GAMES, count: GAMES RUN.log")
    parser.add_argument("--first", type=int, default=910001)
    parser.add_argument("--count", type=int, default=16)
    parser.add_argument("--told", default="", help="people, things, ways, sounds: senses exchanged for the truth")
    args = parser.parse_args()
    if args.what == "run":
        app = battle_world.App(args.files[0], os.environ)
        with args.files[1].open("w", encoding="utf-8") as out:
            for game in battle_world.play(app, battle_world.matches(args.first, args.count), filter(None, args.told.split(","))):
                out.write(json.dumps(game, ensure_ascii=False) + "\n")
                out.flush()
                if not game["reply"].get("ok"):  # an app that cannot play says so itself
                    print("battle_play", json.dumps(game["reply"], ensure_ascii=False)[:300], flush=True)
        app.close()
        print("BATTLE_WORLD_END")
        return 0
    games = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    log = args.files[1].read_text(encoding="utf-8", errors="replace")
    own = [game for game in games if not game.get("again")]
    results = [game["reply"].get("result") or {} for game in own]
    ends = [result["result"] for result in results if result]
    if any(result.get("told") for result in results):
        print("TOLD: a diagnosis, not a score")
    if ends:
        print(f"{len(own)} matches, senses {sorted({result['senses'] for result in results if result})}, {sum(game['seconds'] for game in games):.0f} s; points {statistics.mean(end['points'] for end in ends):.2f}, "
              f"place {statistics.median(end['place'] for end in ends):.0f}, kills {statistics.mean(end['kills'] for end in ends):.2f}, armed {sum(end['armed'] for end in ends)}, dead by the zone {sum(end['died_of'] == 'zone' for end in ends)}")
    failed: list[str] = []
    found, played = battle_world.judge(games, log, failed), battle_world.games(log)[:len(own)]
    for stage, (parts, means) in STAGES.items():
        parts = (parts,) if isinstance(parts, str) else parts
        right, total = (sum(found[part][side] for part in parts) for side in (0, 1))
        print(f"STAGE {stage}: {right} of {total} {means.format(again=', and the first match goes the same way again' if len(own) < len(games) else '')}")
        if "places" in parts:
            print(fails(stage, failed))
        else:  # where it goes decides what it meets, so every match is compared with itself
            print(f"EACH {stage}: " + " ".join(f"{sum(game[part][0] for part in parts)}/{sum(game[part][1] for part in parts)}" for game in played))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
