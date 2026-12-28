#!/usr/bin/env python3
"""Our player in whole games over AUBG's wire, on a mock server on this machine. NOT AUBG: nothing is sent to its server and no score here is its score.

    python scripts/run_offline.py --log RUN.log --repo LOUIS_VISION -- python scripts/run_aubg_mock.py PROGRAM GAMES.jsonl --setting standard --first 991001 --count 1
    … --setting realtime --fps 15 --one-way 20     # the game does not wait; pictures a second, and the network's way in ms
    … --minutes 3                                  # ends each game after so many minutes of this machine's time, as a participant may

PROGRAM (``lines``) runs twice: once as the island behind the server, without eyes, and once as the player, which has only the pictures and the
sound that came over the wire. The words "official: false" stand in every result.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.aubg import adapter, mock, worlds  # noqa: E402
from benchloop.meaning_world import App  # noqa: E402


def quantiles(values: list[float]) -> str:
    ordered = sorted(values) or [0.0]
    return " / ".join(f"{ordered[min(int(len(ordered) * part), len(ordered) - 1)]:.0f}" for part in (0.5, 0.95, 1))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("games", type=Path)
    parser.add_argument("--setting", default="standard", choices=["standard", "realtime"])
    parser.add_argument("--first", type=int, default=991001)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--bots", default="high")
    parser.add_argument("--fps", type=int, default=15)
    parser.add_argument("--codec", default="jpeg", choices=["jpeg", "h264"], help="realtime: how the pictures come; the official stream is h264")
    parser.add_argument("--one-way", type=float, default=0, help="ms")
    parser.add_argument("--check", action="store_true", help="standard: play the same match inside the app too, and compare what is really there at the end")
    parser.add_argument("--minutes", type=float, default=0, help="0: to the end")
    args = parser.parse_args()
    blind = {name: value for name, value in os.environ.items() if name != "GEMMA2_DIR"}
    island, eyes = App(args.program, blind), App(args.program, os.environ)
    seeds = iter(range(args.first, args.first + args.count))
    media = {"standard": {}, "realtime": {"realtime": {**mock.session_rules("realtime")["realtime"], "stream_fps": args.fps}}}
    print("MOCK of AUBG's wire on this machine, our own island. official: false")
    failed = 0
    with mock.MockServer(lambda: worlds.Island(island, next(seeds), args.bots), games=args.count, one_way_s=args.one_way / 1000, rules_over=media, codec=args.codec) as server, args.games.open("w", encoding="utf-8") as out:
        api = adapter.Api(server.base_url, server.key)
        for seed in range(args.first, args.first + args.count):
            player, rows, begun = adapter.LouisVision(eyes), [], time.monotonic()
            if player.senses != "learned":
                print(f"STOP: the player has no eyes: {player.senses}")
                return 1
            game = (adapter.Paused if args.setting == "standard" else adapter.Running)(api, player, rows.append, "island_eye")
            session = api.start(args.setting, "island_eye", "louis-vision", adapter.VERSION)
            timer = threading.Timer(args.minutes * 60, lambda one=session: api.call("POST", f"/sessions/{one}/end", b"{}"))
            timer.daemon = True
            if args.minutes:
                timer.start()
            result = game.play(session)
            timer.cancel()
            answers = Counter((row.get("answer") or {}).get("code") or "taken" for row in rows)
            refused = sum(n for code, n in answers.items() if code != "taken")
            misses = getattr(server.sessions[session].game, "misses", 0)
            delays = [row["answer"]["delay_ms"] for row in rows if (row.get("answer") or {}).get("delay_ms")]
            played = server.sessions[session].game.world.step
            out.write(json.dumps({"seed": seed, "setting": args.setting, "result": result, "decisions": game.decided, "answers": answers, "guarded": game.guarded, "official": False, "rows": rows}, ensure_ascii=False) + "\n")
            out.flush()
            world = server.sessions[session].game.world
            if args.setting == "standard" and args.check:
                # The same match without a wire: the player inside the app, as far as this one came.
                there = world.truth()
                eyes.call("world_new", seed=seed, size=32, profile="battleground")
                eyes.call("battle_begin", rules="official_like", bots=args.bots, seed=seed)
                eyes.call("battle_play", rules="official_like", bots=args.bots, steps=played)
                here = eyes.call("battle_truth")["result"]
                apart = {name: (there[name], here[name]) for name in there if there[name] != here[name]}
                print(f"  the same match inside the app is {'the same' if not apart else 'ANOTHER: ' + json.dumps(apart)[:600]}")
                failed += bool(apart)
            found = result["outcome"] or {}
            print(f"seed {seed} {args.setting}: {result['reason']}, place {found.get('placement')}, kills {found.get('kills')}, {found.get('survival_s') or 0:.0f} s of the match, {time.monotonic() - begun:.0f} s here; "
                  f"{game.decided} decisions over {played} steps, {dict(answers)}, held back {game.guarded}, misses {misses}, calls tried again {api.tries}, waited {api.waited_s:.0f} s to call no faster than allowed, lines lost {getattr(game, 'lost', 0)}")
            print(f"  the player's own time, ms (half / 95% / most): {quantiles([sum(one) for one in player.spent])}"
                  + (f"; picture to input {quantiles(delays)} ms; the server's clock at most {getattr(server.sessions[session], 'behind', 0) * 1000:.0f} ms late" if delays else ""))
            print(f"  it said: {dict(Counter(row['why'] for row in rows).most_common(6))}")
            failed += refused + game.guarded + misses
    for app in (island, eyes):
        app.close()
    print("official: false")
    if failed:
        print(f"FAILED: {failed} acts were refused, held back or missed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
