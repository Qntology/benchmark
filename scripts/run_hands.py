#!/usr/bin/env python3
"""Our player with its hands, in real time, on our own island. Nothing else can be played.

    python scripts/run_offline.py --log RUN.log --repo LOUIS_VISION -- python scripts/run_hands.py LINES.exe --seconds 60 --seed 991001
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import seeds  # noqa: E402
from benchloop.aubg import adapter, hands, worlds  # noqa: E402
from benchloop.meaning_world import App  # noqa: E402


class Counted:
    """A clock that only goes on when somebody waits or thinks, and the player that thinks for a fixed time by it."""

    def __init__(self, player, think_s: float) -> None:
        self.player, self.think_s, self.at = player, think_s, 0.0

    def __call__(self) -> float:
        return self.at

    def sleep(self, seconds: float) -> None:
        self.at += seconds

    @property
    def pictures(self):
        return self.player.pictures

    def answer(self, *what):
        self.at += self.think_s
        return self.player.answer(*what)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--seed", type=int, default=991001)
    parser.add_argument("--bots", default="middle")
    parser.add_argument("--fps", type=int, default=15, help="new pictures in a second; 15 is the condition for a weak PC")
    parser.add_argument("--by-risk", action="store_true", help="15 pictures a second while nothing is near, 24 in danger, 30 in a fight")
    parser.add_argument("--behind", type=int, default=0, help="pictures kept in store before one is shown")
    parser.add_argument("--think-ms", type=float, help="do not wait for the clock: every decision counts as so long. The same seed then plays the same")
    args = parser.parse_args()
    print(seeds.ask(ROOT, args.seed, 1), flush=True)
    island = App(args.program, {name: value for name, value in os.environ.items() if name != "GEMMA2_DIR"})
    eyes = App(args.program, os.environ)
    player = adapter.LouisVision(eyes)
    if player.senses != "learned":
        print(f"STOP: the player has no eyes: {player.senses}")
        return 1
    if args.by_risk:
        args.fps = 15
    clock = Counted(player, args.think_ms / 1000) if args.think_ms is not None else None
    now, sleep = (clock, clock.sleep) if clock else (time.monotonic, time.sleep)
    place = hands.Island(worlds.Island(island, args.seed, args.bots), now, args.fps, args.behind)
    watch = hands.Watch(hands.our_island(args.seconds / 60 + 5, now), now=now)
    report = hands.Hands(place, clock or player, watch, sleep=sleep, now=now, by_risk=args.by_risk).play(int(args.seconds * 30))
    spent = sorted(report.spent_s) or [0.0]
    print(f"OUR OWN ISLAND, official: false. {report.steps} steps, {report.decisions} decisions, {report.held_back} held back; a decision took {spent[len(spent) // 2] * 1000:.0f} ms (half), "
          f"{spent[int(len(spent) * .95)] * 1000:.0f} ms (95 %); steps without a key while it thought {report.idle}; at most {report.latest_s * 1000:.0f} ms behind the clock. Ended: {report.ended}. Keys down: {len(place.down)}")
    truth = place.world.truth()
    print(f"RISK {dict(player.risks)}: {place.pictures / max(report.steps / 30, 1):.1f} pictures a second on average")
    print(f"SEED {args.seed} fps {'by risk' if args.by_risk else args.fps} behind {args.behind} think {args.think_ms}: alive {truth['died_of'] is None}, place {truth['place']}, kills {truth['kills']}, walked {truth['walked_m']:.0f} m, points {truth.get('points')}")
    for app in (island, eyes):
        app.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
