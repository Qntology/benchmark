"""louis-vision's player in worlds the app makes itself: does it see right what stands there, and how far does it get?

Only commands of the app's screen are used: ``world_new`` makes a world, ``game_play`` lets the player play in it. What it
saw is counted from the app's own record (``[PLAY LOOK]``: right/all for blocks, mobs and the level of the ground).
"""
from __future__ import annotations

import itertools
import re
import time
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from .meaning_world import App

LOOK = re.compile(r"^\[PLAY LOOK\] t\d+ blocks (\d+)/(\d+) mobs (\d+)/(\d+) ground (\d+)/(\d+)")
OVER = re.compile(r"^\[PLAY\] (\w+) eyes")
SEEN = ("blocks", "mobs", "ground")
TERRAINS, SIZES = ("open", "rugged"), (64, 96)
LADDER = 13  # rungs, for an app that cannot say so because it does not play


def worlds(first: int, count: int) -> list[dict[str, Any]]:
    """Seeds one after the other; terrain and size take turns, so that every kind comes equally often."""
    kinds = itertools.cycle(itertools.product(SIZES, TERRAINS))
    return [{"seed": seed, "size": size, "terrain": terrain, "profile": "minecraft_like"} for seed, (size, terrain) in zip(range(first, first + count), kinds)]


def play(app: App, plan: Iterable[Mapping[str, Any]], ticks: int) -> Iterator[dict[str, Any]]:
    """Every world of the plan, then the first one ``again``: what is new after the start of an app must not decide how it plays."""
    plan = list(plan)
    for number, world in enumerate([*plan, plan[0]]):
        started = time.monotonic()
        made = app.call("world_new", **world)
        reply = app.call("game_play", ticks=ticks, trace=True) if made.get("ok") else made
        yield {"world": dict(world), "seconds": round(time.monotonic() - started, 1), "reply": reply, **({"again": True} if number == len(plan) else {})}


def looks(log: str) -> list[dict[str, tuple[int, int]]]:
    """What was seen in each game, right and all, in the order they were played."""
    games: list[dict[str, tuple[int, int]]] = []
    now = dict.fromkeys(SEEN, (0, 0))
    for line in log.splitlines():
        if look := LOOK.match(line):
            numbers = [int(number) for number in look.groups()]
            now = {what: (now[what][0] + numbers[2 * i], now[what][1] + numbers[2 * i + 1]) for i, what in enumerate(SEEN)}
        elif OVER.match(line):
            games.append(now)
            now = dict.fromkeys(SEEN, (0, 0))
    return games


def walks(log: str) -> list[list[str]]:
    """The looks of every game, word for word: two games with the same looks were walked the same way."""
    games: list[list[str]] = [[]]
    for line in log.splitlines():
        if LOOK.match(line):
            games[-1].append(line.strip())
        elif OVER.match(line):
            games.append([])
    return games[:-1]


def judge(answers: Iterable[Mapping[str, Any]], log: str, failed: list[str] | None = None) -> dict[str, tuple[int, int]]:
    """Stage -> (right, all). A game that could not be played counts all its rungs as missed; peeking at the truth makes every rung wrong.
    The first world played again only has to be walked as the first time. ``failed`` gets the names of the rungs that were not reached."""
    answers = list(answers)
    count = dict.fromkeys((*SEEN, "rungs"), (0, 0))
    again, walked = sum(bool(answer.get("again")) for answer in answers), walks(log)
    if again:
        count["rungs"] = (int(len(walked) == len(answers) and walked[-1] == walked[0]), 1)
        if failed is not None and not count["rungs"][0]:
            failed.append("the first world is walked in another way")
        answers = [answer for answer in answers if not answer.get("again")]
    for game in looks(log)[:len(answers)]:
        for what in SEEN:
            count[what] = (count[what][0] + game[what][0], count[what][1] + game[what][1])
    ladder = max((answer["reply"]["result"]["ladder_len"] for answer in answers if answer["reply"].get("ok")), default=LADDER)
    for answer in answers:
        result = answer["reply"].get("result") or {}
        honest = answer["reply"].get("ok") and result.get("truth_reads") == 0
        reached = result["milestones_reached"] if honest else 0
        count["rungs"] = (count["rungs"][0] + reached, count["rungs"][1] + ladder)
        if failed is not None:
            failed += [f"world {(answer.get('world') or {}).get('seed')} rung {rung}" for rung in range(reached + 1, ladder + 1)]
    return count
