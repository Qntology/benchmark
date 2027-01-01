"""louis-vision's player among 99 bots: does it read, see and hear right what is there, does it get where it wants to go, and what place does it take?

Built like ``play_world`` (the Minecraft-like worlds). Only commands of the app's screen are used: ``world_new`` makes a match,
``battle_play`` lets the player play it. What it sensed is counted from the app's own record (``[BATTLE LOOK]``: right/all).
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from .meaning_world import App

SENSED = ("signs", "people", "things", "open", "sounds", "shooters")
# Everybody who shoots where several do is counted since 2026-12-28; older records do not say it.
LOOK = re.compile(r"^\[BATTLE LOOK\] t\d+ " + " ".join(rf"{what} (\d+)/(\d+)" for what in SENSED[:-1]) + r"(?: shooters (\d+)/(\d+))?")
COMPASS = re.compile(r" (heading|compass) (\d+)/(\d+)")  # the compass by itself, since 2026-12-30: among five signs a misread one was hidden
OVER = re.compile(r"^\[BATTLE\] (\w+) senses, .* runs (\d+)/(\d+), place")
TIME = re.compile(r"^\[BATTLE TIME\] in time (\d+)/(\d+)")
PARTS = ("begins", *SENSED, "time", "runs", "places")
BROKEN = ("[ISLAND EYES]", "[BATTLE EARS]")  # written when a sense could not answer; the app plays on without it and still calls itself learned
RULES = ("island", "official_like", "official_screen", "official_green", "official_close", "official_graded", "field")  # official_like: plane, official keys, real bullets, bots that let a match last
BEGINS = 3  # checks of a beginning: down from the plane within two and a half minutes, beside a house, a rifle within ninety seconds of landing
LEFT = {850: 27}  # about so many are left in AUBG then: the middle place of its two best rows beside their middle survival (2026-12-28, not read again)
SETTINGS = ("standard", "realtime")  # the game waits for the player, or it does not
MOST = 10  # points for the best place
EMPTY = 0.05  # of its life: longer with an empty rifle and rounds beside it is a rifle forgotten, not one being loaded
STUCK_S = 60  # seconds of a match: longer with the keys of its feet down and no step made is a player that does not know that it is caught
MAP_OPEN = 0.25  # of the way down from the plane: longer with the open map before it is a way down on which the eye saw nothing
# What the island lets it do and an app says how often it did. Windows to climb through and doors to open were there for days, and nobody saw that it never used them.
ABILITIES = ("doors_opened", "vaults", "panes_broken", "drops", "free_look_s", "leaned_s")
# Words on trial that change the island for everybody on it, the bots too. A player that is set beside another on another island is not measured.
ISLAND_WORDS = ("no-lean", "no-parts", "no-lamp", "one-gun", "one-recoil", "bright-rooms", "dusk", "night", "graded", "fresh-arms", "fresh-legs", "official-parts")
USED_IN = 8  # matches: in fewer, one that is not used says little
LEVELS = ("low", "middle", "high")
# A drill asks for one skill, and so belongs to one stage.
DRILLS = {"source": "sounds", "house": "runs", "zone": "runs", "duel": "places"}


def matches(first: int, count: int) -> list[dict[str, Any]]:
    """One match for every seed. The size is that of the robot's world beside it, which the match does not use."""
    return [{"seed": seed, "size": 32, "profile": "battleground"} for seed in range(first, first + count)]


def play(app: App, plan: Iterable[Mapping[str, Any]], told: Iterable[str] = (), bots: str = "old", setting: str = "standard",
         pace: Mapping[str, int] | None = None, rules: str = "island") -> Iterator[dict[str, Any]]:
    """Every match of the plan, then the first one ``again``: what is new after the start of an app must not decide how it plays."""
    plan, told = list(plan), list(told)
    for number, world in enumerate([*plan, plan[0]]):
        started = time.monotonic()
        made = app.call("world_new", **world)
        reply = app.call("battle_play", trace=True, **({"bots": bots} if bots else {}), **({"rules": rules} if rules != "island" else {}), **({"told": told} if told else {}), **({"setting": setting} if setting != "standard" else {}), **({"pace": dict(pace)} if pace else {})) if made.get("ok") else made
        yield {"world": dict(world), **({"rules": rules} if rules != "island" else {}), "seconds": round(time.monotonic() - started, 1), "reply": reply, **({"again": True} if number == len(plan) else {})}


def drill(app: App, first: int, times: int, told: Iterable[str] = (), drills: Iterable[str] = DRILLS, levels: Iterable[str] = LEVELS) -> Iterator[dict[str, Any]]:
    """Every drill at every level on the same seeds, and the very first trial once more."""
    told = list(told)
    app.call("world_new", **matches(first, 1)[0])
    plan = [{"drill": name, "level": level, "seed": seed} for name in drills for level in levels for seed in range(first, first + times)]
    for number, trial in enumerate([*plan, *plan[:1]]):
        reply = app.call("battle_drill", **trial, **({"told": told} if told else {}))
        yield {"trial": trial, "reply": reply, **({"again": True} if number == len(plan) else {})}


def judge_drills(answers: Iterable[Mapping[str, Any]], failed: list[str] | None = None) -> dict[tuple[str, str], tuple[int, int]]:
    """(drill, level) -> (passed, tried), for senses of its own only. A drill that could not be tried or was told the truth is not passed.
    ``("again", "")`` says whether the first trial went the same way twice."""
    answers = list(answers)
    count: dict[tuple[str, str], tuple[int, int]] = {}
    own = [answer for answer in answers if not answer.get("again")]
    for answer in own:
        trial, result = answer["trial"], answer["reply"].get("result") or {}
        good = bool(answer["reply"].get("ok")) and not result.get("told") and bool((result.get("end") or {}).get("passed"))
        right, tried = count.get((trial["drill"], trial["level"]), (0, 0))
        count[trial["drill"], trial["level"]] = (right + good, tried + 1)
        if failed is not None and not good:
            failed.append(f"{trial['drill']} {trial['level']} {trial['seed']}")
    if len(own) < len(answers) and own:
        same = answers[-1]["reply"].get("result") == own[0]["reply"].get("result")
        count["again", ""] = (int(same), 1)
        if failed is not None and not same:
            failed.append("the first trial goes another way")
    return count


def games(log: str) -> list[dict[str, Any]]:
    """What was sensed in each match, right and all, and its record word for word, in the order they were played."""
    out: list[dict[str, Any]] = []
    now: dict[str, Any] = {**dict.fromkeys(SENSED, (0, 0)), "words": []}
    for line in log.splitlines():
        if look := LOOK.match(line):
            for what, right, asked in COMPASS.findall(line):  # what it goes by, and what was read before it set that right
                now[what] = (now.get(what, (0, 0))[0] + int(right), now.get(what, (0, 0))[1] + int(asked))
            numbers = [int(number or 0) for number in look.groups()]
            now.update({what: (now[what][0] + numbers[2 * i], now[what][1] + numbers[2 * i + 1]) for i, what in enumerate(SENSED)})
            now["words"].append(line.strip())
        elif over := OVER.match(line):
            out.append({**now, "runs": (int(over[2]), int(over[3])), "time": (0, 0)})
            now = {**dict.fromkeys(SENSED, (0, 0)), "words": []}
        elif (time_line := TIME.match(line)) and out:
            out[-1]["time"] = (int(time_line[1]), int(time_line[2]))
    return out


def curve(app: App, first: int, times: int, rules: str = "official_like", at: Iterable[int] = (60, 180, 300, 600, 850, 1200)) -> dict[int, float]:
    """How many are left at every moment when only the bots play: whether the island is like the game it stands for."""
    app.call("world_new", **matches(first, 1)[0])
    reply = app.call("battle_curve", rules=rules, seed=first, times=times, at=list(at))
    if not reply.get("ok"):
        raise ValueError(f"the app gives no curve: {reply}")
    found = reply.get("result") or reply
    return {second: sum(row[k] for row in found["left"]) / len(found["left"]) for k, second in enumerate(found["at"])}


def begins(answer: Mapping[str, Any]) -> tuple[int, int, list[str]]:
    """The checks of a beginning that hold, all of them, and the names of the others. A match that begins on the ground has none."""
    result = answer["reply"].get("result") or {}
    if not {result.get("rules"), answer.get("rules")} & set(RULES[1:]):  # all of them begin in the plane
        return 0, 0, []
    end = result.get("result") or {}
    landed, house, rifle = end.get("landed_s"), end.get("landed_from_house_m"), end.get("rifle_s")
    held = {"down within 150 s": landed is not None and landed <= 150, "beside a house": house is not None and house <= 25,
            "a rifle within 90 s": rifle is not None and landed is not None and rifle - landed <= 90}
    if end.get("flight_s"):  # an app that does not say it is not asked
        held["the map shut for most of the way down"] = end.get("flight_map_open_s", 0) <= MAP_OPEN * end["flight_s"]
    return sum(held.values()), len(held), [name for name, good in held.items() if not good]


def used(answers: Iterable[Mapping[str, Any]]) -> dict[str, float]:
    """How much it made of each thing the island lets it do, in all matches together; only what the app says in every one of them."""
    ends = [((answer["reply"].get("result") or {}).get("result") or {}) for answer in answers if not answer.get("again")]
    ends = [end for end in ends if end]
    return {what: sum(end[what] for end in ends) for what in ABILITIES if ends and all(end.get(what) is not None for end in ends)}


LATER = ("flight_s", "flight_map_open_s", "empty_s", "stuck_s", *ABILITIES)  # what programs began to say one after the other


def alike(answers: list[dict[str, Any]], beside: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The matches without what the program they are set beside does not say, and what that is. A check that only the newer one can be asked
    was taken for a loss: the three checks of a beginning held 78 times of 84 in both, and 78 of 112 stood against it (2026-12-30)."""
    ends = [end for answer in beside if (end := (answer["reply"].get("result") or {}).get("result"))]
    dumb = [what for what in LATER if ends and any(end.get(what) is None for end in ends)]
    answers = json.loads(json.dumps(answers))
    said = set()
    for answer in answers:
        end = (answer["reply"].get("result") or {}).get("result") or {}
        said |= {what for what in dumb if end.pop(what, None) is not None}
    return answers, [what for what in dumb if what in said]


def another_island(log: str, beside: str) -> list[str]:
    """The words that make the islands of two runs different ones. Without leaning for the player its bots did not lean either, and the
    old way looked 86 s better on that easier island (2026-12-31)."""
    words = [set("".join(re.findall(r"^ISLAND WITH (.*)$", text, re.M)).split()) for text in (log, beside)]
    return sorted(words[0] ^ words[1])


FIT = re.compile(r"^\[BATTLE FIT\] t(\d+) (.*)$", re.M)
# What does not go on a gun in the field, kept here and not asked of the app: a sight that magnifies on a submachine gun that is good for 65 m,
# six powers on the 7.62x39, a muzzle of another calibre, a grip where there is no rail. Slots: sight, muzzle, grip, magazine, rail.
GUNS = ("carbine", "7.62x39 rifle", "submachine gun", "battle rifle")
NEVER = {(1, 0): {6}, (2, 0): {3, 4, 5, 6}, (2, 1): {1, 2}, (2, 3): {1}, (3, 2): {1, 2, 3}}


def misfits(log: str) -> list[str]:
    """Parts on guns that do not take them, by the app's own record. A submachine gun went about with a high power sight, and the user
    had to say so (2027-01-01). Runs that ask for the parts of the official game say it in ISLAND WITH and are not held to this."""
    if "official-parts" in " ".join(re.findall(r"^ISLAND WITH (.*)$", log, re.M)).split():
        return []
    found = {}
    for step, carried in FIT.findall(log):
        for gun, parts in (one.split(":") for one in carried.split()):
            for slot, kind in enumerate(map(int, parts.split(","))):
                if kind in NEVER.get((int(gun), slot), ()):
                    found.setdefault((int(gun), slot, kind), step)
    return [f"{GUNS[gun]} with {('sight', 'muzzle', 'grip', 'magazine', 'rail')[slot]} {kind}, first at step {step}" for (gun, slot, kind), step in sorted(found.items())]


OFF = re.compile(r"^\[BATTLE AREAS\] t(\d+) .* off ([\d.]+) m", re.M)
LOST_M = 15.0
ON_LAND = 1800  # steps: before, it is still in the air


def lost(log: str) -> tuple[int, int, float]:
    """How often the player took itself to be somewhere else on the island, of how many times asked, and by how many metres it is off in the middle.
    Its place was read 400 m wrong every other look at the map, and was one of six signs that were counted together: the stage said 98 %."""
    off = sorted(float(metres) for step, metres in OFF.findall(log) if int(step) > ON_LAND)
    return sum(metres > LOST_M for metres in off), len(off), off[len(off) // 2] if off else 0.0


def broken(log: str) -> list[str]:
    """What the app said of a sense that failed. Such a run says nothing about the player."""
    return [line.strip() for line in log.splitlines() if line.startswith(BROKEN)]


def mean_points(answers: Iterable[Mapping[str, Any]]) -> float:
    """Points of our own mode a match. A match that could not be played or did not end counts, with none."""
    own = [answer for answer in answers if not answer.get("again")]
    earned = [points(answer) for answer in own]
    return sum(sum(one) for one in earned if one) / len(own) if own else 0.0


HIGHEST = 109  # 10 for the place and 99 others


def scores(answers: Iterable[Mapping[str, Any]]) -> tuple[dict[str, float], dict[str, str]]:
    """Case -> points as a share of the highest, for the judge, and case -> seed: the same island under three levels of bots is one witness.
    Single matches made +0.026 a gain that grouped by seed was none (hn1 against hn2, 2026-12-28)."""
    out, groups = {}, {}
    for answer in answers:
        if answer.get("again"):
            continue
        said = answer["reply"].get("result") or {}
        if said.get("told"):
            raise ValueError("a match in this file was told the truth; it is a diagnosis and no score")
        seed = str((answer.get("world") or {}).get("seed"))
        case = " ".join(str(part) for part in ("match", seed, said.get("rules", "island"), said.get("bots"), said.get("setting", "standard")))
        if ground := said.get("map"):  # one seed makes two worlds on two maps; the first map has no name in the records
            case, seed = f"{case} {ground}", f"{ground} {seed}"
        out[case], groups[case] = sum(points(answer) or (0, 0)) / HIGHEST, seed
    return out, groups


def points(answer: Mapping[str, Any]) -> tuple[int, int] | None:
    """Points for the place and kills of a match played to its end with the player's own senses. Told the truth, it earns nothing."""
    reply = answer["reply"]
    result = reply.get("result") or {}
    if not reply.get("ok") or result.get("told") or not result.get("over"):
        return None
    end = result["result"]
    return end["points"] - end["kills"], end["kills"]


def loaded(answer: Mapping[str, Any]) -> tuple[int, int]:
    """Whether it did not go about with an empty rifle while it had rounds for it; nothing is asked of an app that does not say how long it did.
    Two of the best matches spent 705 of 1,248 s so, and place and kills told nobody (seen in their films, 2026-12-30)."""
    end = (answer["reply"].get("result") or {}).get("result") or {}
    if end.get("empty_s") is None:
        return 0, 0
    return int(points(answer) is not None and end["empty_s"] <= EMPTY * max(end["survival_s"], 1)), 1


def came_away(answer: Mapping[str, Any]) -> tuple[int, int]:
    """Whether it was not caught for long at one thing. One player walked at the post of a door for 539 s with the room open beside it; the mean of
    48 matches made 31 s of that, and nobody looked (977214, 2026-12-31)."""
    end = (answer["reply"].get("result") or {}).get("result") or {}
    if end.get("stuck_s") is None:
        return 0, 0
    return int(points(answer) is not None and end["stuck_s"] <= STUCK_S), 1


def judge(answers: Iterable[Mapping[str, Any]], log: str, failed: list[str] | None = None) -> dict[str, tuple[int, int]]:
    """Part -> (right, all). A match that could not be played, was not played to its end or was told the truth earns nothing.
    The first match played again only has to go as the first time. ``failed`` gets a name for every point that was not earned, so that
    a match that lost points cannot hide behind one that won some."""
    answers, played = list(answers), games(log)
    count = dict.fromkeys(PARTS, (0, 0))
    own = [answer for answer in answers if not answer.get("again")]
    if len(own) < len(answers):
        same = len(played) == len(answers) and played[-1]["words"] == played[0]["words"]
        count["places"] = (int(same), 1)
        if failed is not None and not same:
            failed.append("the first match goes another way")
    for game in played[:len(own)]:
        for what in (*SENSED, "runs", "time"):
            count[what] = (count[what][0] + game[what][0], count[what][1] + game[what][1])
    for answer in own:
        right, asked, _ = begins(answer)
        count["begins"] = (count["begins"][0] + right, count["begins"][1] + asked)
        earned = points(answer)
        place = earned[0] if earned else 0
        full, held = loaded(answer)
        free, walked = came_away(answer)
        count["runs"] = (count["runs"][0] + free, count["runs"][1] + walked)
        count["places"] = (count["places"][0] + place + full, count["places"][1] + MOST + held)
        if failed is not None:
            said = answer["reply"].get("result") or {}
            name = " ".join(str(part) for part in ("match", (answer.get("world") or {}).get("seed"), said.get("bots"), said.get("setting")) if part is not None)
            failed += [f"{name}: point {point} for the place" for point in range(place + 1, MOST + 1)]
            if full < held:
                failed.append(f"{name}: an empty rifle for {answer['reply']['result']['result']['empty_s']:.0f} s")
            if free < walked:
                failed.append(f"{name}: caught for {answer['reply']['result']['result']['stuck_s']:.0f} s")
    if len(own) >= USED_IN and (did := used(own)):
        count["runs"] = (count["runs"][0] + sum(much > 0 for much in did.values()), count["runs"][1] + len(did))
    return count
