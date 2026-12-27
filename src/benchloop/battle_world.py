"""louis-vision's player among 99 bots: does it read, see and hear right what is there, does it get where it wants to go, and what place does it take?

Built like ``play_world`` (the Minecraft-like worlds). Only commands of the app's screen are used: ``world_new`` makes a match,
``battle_play`` lets the player play it. What it sensed is counted from the app's own record (``[BATTLE LOOK]``: right/all).
"""
from __future__ import annotations

import re
import time
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from .meaning_world import App

SENSED = ("signs", "people", "things", "open", "sounds")
LOOK = re.compile(r"^\[BATTLE LOOK\] t\d+ " + " ".join(rf"{what} (\d+)/(\d+)" for what in SENSED))
OVER = re.compile(r"^\[BATTLE\] (\w+) senses, .* runs (\d+)/(\d+), place")
PARTS = (*SENSED, "runs", "places")
MOST = 10  # points for the best place


def matches(first: int, count: int) -> list[dict[str, Any]]:
    """One match for every seed. The size is that of the robot's world beside it, which the match does not use."""
    return [{"seed": seed, "size": 32, "profile": "battleground"} for seed in range(first, first + count)]


def play(app: App, plan: Iterable[Mapping[str, Any]], told: Iterable[str] = ()) -> Iterator[dict[str, Any]]:
    """Every match of the plan, then the first one ``again``: what is new after the start of an app must not decide how it plays."""
    plan, told = list(plan), list(told)
    for number, world in enumerate([*plan, plan[0]]):
        started = time.monotonic()
        made = app.call("world_new", **world)
        reply = app.call("battle_play", trace=True, **({"told": told} if told else {})) if made.get("ok") else made
        yield {"world": dict(world), "seconds": round(time.monotonic() - started, 1), "reply": reply, **({"again": True} if number == len(plan) else {})}


def games(log: str) -> list[dict[str, Any]]:
    """What was sensed in each match, right and all, and its record word for word, in the order they were played."""
    out: list[dict[str, Any]] = []
    now: dict[str, Any] = {**dict.fromkeys(SENSED, (0, 0)), "words": []}
    for line in log.splitlines():
        if look := LOOK.match(line):
            numbers = [int(number) for number in look.groups()]
            now.update({what: (now[what][0] + numbers[2 * i], now[what][1] + numbers[2 * i + 1]) for i, what in enumerate(SENSED)})
            now["words"].append(line.strip())
        elif over := OVER.match(line):
            out.append({**now, "runs": (int(over[2]), int(over[3]))})
            now = {**dict.fromkeys(SENSED, (0, 0)), "words": []}
    return out


def points(answer: Mapping[str, Any]) -> tuple[int, int] | None:
    """Points for the place and kills of a match played to its end with the player's own senses. Told the truth, it earns nothing."""
    reply = answer["reply"]
    result = reply.get("result") or {}
    if not reply.get("ok") or result.get("told") or not result.get("over"):
        return None
    end = result["result"]
    return end["points"] - end["kills"], end["kills"]


def judge(answers: Iterable[Mapping[str, Any]], log: str, failed: list[str] | None = None) -> dict[str, tuple[int, int]]:
    """Part -> (right, all). A match that could not be played, was not played to its end or was told the truth earns nothing.
    The first match played again only has to go as the first time. ``failed`` gets the names of the matches without a point."""
    answers, played = list(answers), games(log)
    count = dict.fromkeys(PARTS, (0, 0))
    own = [answer for answer in answers if not answer.get("again")]
    if len(own) < len(answers):
        same = len(played) == len(answers) and played[-1]["words"] == played[0]["words"]
        count["places"] = (int(same), 1)
        if failed is not None and not same:
            failed.append("the first match goes another way")
    for game in played[:len(own)]:
        for what in (*SENSED, "runs"):
            count[what] = (count[what][0] + game[what][0], count[what][1] + game[what][1])
    for answer in own:
        earned = points(answer)
        place = earned[0] if earned else 0
        count["places"] = (count["places"][0] + place, count["places"][1] + MOST)
        if failed is not None and place == 0:
            failed.append(f"match {(answer.get('world') or {}).get('seed')} without a point")
    return count
