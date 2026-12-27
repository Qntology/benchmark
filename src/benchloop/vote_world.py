"""Three months of votes whose truth is known: does premium-discount's server say which evaluations are worth something?

People differ in how they vote, not only in what they think: some are pleased with everything, some with nothing, some
press at random, and one gives more votes than ten others together. Places differ too: in one nearly everything is
praised, in another hardly anything. The worth of a few evaluations changes on the way. Writers vote for themselves,
guests vote without a name, and people press twice. The numbers below were set before anything was measured.

Seven votes are little, and chance often speaks louder than worth. So a verdict is held against the one of a judge who
knows every person and place and only has to weigh the same votes, and only where that judge is sure. The server never
calls bad what more people praise than blame, however much its neighbours are praised: that is its policy ("floor"),
not a mistake, if the rank it gives points the right way.

How many evaluations are ordinary is the scenario's guess, and a threshold can be right for that guess only. So there are
four kinds of worlds (``KINDS``), and the judge knows which one it is. The verdicts are also read on the way (``READ_ON``):
one that changes although nobody has voted there since tells people nothing they can understand.
"""
from __future__ import annotations

import functools
import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

DAYS = 90
DAY = 86_400_000
MOODS = {"garden.example": 1.6, "books.example": 0.8, "tools.example": 0.0, "travel.example": 0.0, "repair.example": -0.8, "tickets.example": -1.4}  # how much a place praises
WORTH = {"good": 1.5, "ordinary": 0.0, "bad": -1.5}
HABITS = {"fair": (0.60, 0.0, 1.0), "pleased": (0.17, 2.5, 0.4), "displeased": (0.13, -2.5, 0.4), "random": (0.10, 0.0, 0.0)}  # share of the people, what they add, how much the worth counts for them
TIER = {"good": "premium", "ordinary": "neutral", "bad": "discount"}
SHARES = {"good": 0.25, "bad": 0.25, "ordinary": 0.5}
KINDS = {"usual": SHARES, "mostly ordinary": {"good": 0.15, "bad": 0.15, "ordinary": 0.7}, "few ordinary": {"good": 0.35, "bad": 0.35, "ordinary": 0.3},
         "mostly good": {"good": 0.45, "bad": 0.15, "ordinary": 0.4}}  # what the evaluations of every place are worth
READ_ON = (30, 40, 50, 60, 70, 80, DAYS - 1)  # after these days people read the verdicts
CHANGE, TURNS = 0.1, (40, 60)  # one in ten evaluations changes its worth between these days
ENOUGH = 4  # so many people with a name have to have voted before a verdict is asked for
SURE = 0.65  # how sure the judge who knows everything has to be


@dataclass
class Evaluation:
    name: str
    place: str
    writer: str
    day: int
    worth: str          # at the end
    before: str         # until ``turn``
    turn: int


@dataclass(frozen=True)
class Vote:
    day: int
    voter: str          # "" is a guest
    evaluation: str
    value: int


@dataclass(eq=False)
class World:
    people: dict[str, str]
    evaluations: list[Evaluation]
    votes: list[Vote] = field(default_factory=list)
    shares: Mapping[str, float] = field(default_factory=lambda: SHARES)


def praise(place: str, habit: str, worth: str) -> float:
    """How likely somebody of this habit praises something of this worth in this place."""
    _, extra, counts = HABITS[habit]
    return 1 / (1 + math.exp(-(MOODS[place] + extra + counts * WORTH[worth])))


def world(seed: int, people: int = 40, each: int = 20, kind: str = "usual") -> World:
    rng = random.Random(seed)
    habits = [habit for habit, (share, _, _) in HABITS.items() for _ in range(round(share * people))]
    names = {f"person{i:02d}": habit for i, habit in enumerate((habits + ["fair"] * people)[:people])}
    busy = rng.choice([name for name, habit in names.items() if habit == "pleased"])
    eager = {name: 0.75 if name == busy else rng.uniform(0.04, 0.2) for name in names}
    evaluations = []
    for place in MOODS:
        worths = [worth for worth, share in KINDS[kind].items() for _ in range(round(share * each))]
        rng.shuffle(worths)
        for i, worth in enumerate(worths):
            turns = rng.random() < CHANGE
            before = rng.choice([other for other in WORTH if other != worth]) if turns else worth
            evaluations.append(Evaluation(f"{place.split('.')[0]}{i:02d}", place, rng.choice(list(names)), rng.randrange(0, 30), worth, before, rng.randrange(*TURNS) if turns else 0))
    votes = []
    for evaluation in evaluations:
        for name, habit in names.items():
            for _ in range(1 + (rng.random() < 0.15)):  # some press twice
                if name != evaluation.writer and rng.random() > eager[name]:
                    continue
                if name == evaluation.writer and rng.random() > 0.5:
                    continue
                day = rng.randrange(evaluation.day + 1, DAYS)
                worth = evaluation.before if day < evaluation.turn else evaluation.worth
                votes.append(Vote(day, name, evaluation.name, 1 if name == evaluation.writer or rng.random() < praise(evaluation.place, habit, worth) else -1))
        votes += [Vote(rng.randrange(evaluation.day + 1, DAYS), "", evaluation.name, rng.choice((1, 1, 1, -1))) for _ in range(rng.randrange(3))]
    votes.sort(key=lambda vote: vote.day)
    return World(names, evaluations, votes, KINDS[kind])


@functools.lru_cache(maxsize=4)
def counted(world: World) -> dict[str, dict[str, Vote]]:
    """evaluation -> person -> the vote that counts: the last one of everybody with a name who has not written it."""
    writer = {evaluation.name: evaluation.writer for evaluation in world.evaluations}
    last: dict[str, dict[str, Vote]] = {evaluation.name: {} for evaluation in world.evaluations}
    for vote in world.votes:
        if vote.voter and vote.voter != writer[vote.evaluation]:
            last[vote.evaluation][vote.voter] = vote
    return last


def knowing(world: World) -> dict[str, dict[str, float]]:
    """evaluation -> worth -> how likely, for a judge who knows the people and the places and sees the same votes."""
    out = {}
    for evaluation in world.evaluations:
        logs = {}
        for worth in WORTH:
            logs[worth] = math.log(world.shares[worth])
            for name, vote in counted(world)[evaluation.name].items():
                def likely(of: str, vote: Vote = vote, habit: str = world.people[name]) -> float:
                    up = praise(evaluation.place, habit, of)
                    return up if vote.value > 0 else 1 - up
                other = CHANGE * min(1.0, max(0.0, (TURNS[1] - vote.day) / (TURNS[1] - TURNS[0])))  # an old vote may be about what it was before
                logs[worth] += math.log((1 - other) * likely(worth) + other * sum(likely(of) for of in WORTH if of != worth) / 2)
        top = max(logs.values())
        whole = sum(math.exp(value - top) for value in logs.values())
        out[evaluation.name] = {worth: math.exp(value - top) / whole for worth, value in logs.items()}
    return out


def scores(world: World, verdicts: Mapping[str, Mapping[str, Any]]) -> dict[str, float]:
    """evaluation -> how likely the verdict that people see is right, for the judge who knows everything. This weighs chance out, so fewer worlds decide."""
    votes, worth = counted(world), {tier: worth for worth, tier in TIER.items()}
    return {name: likely.get(worth.get(verdicts.get(name, {}).get("tier"), ""), 0.0) for name, likely in knowing(world).items() if len(votes[name]) >= ENOUGH}


def judge(world: World, verdicts: Mapping[str, Mapping[str, Any]], failed: dict[str, list[str]] | None = None) -> dict[str, tuple[int, int]]:
    """What the server says at the end. ``verdicts``: evaluation -> up, down, value, tier, rank, reasons. ``failed`` gets the names of what is wrong."""
    votes, right = counted(world), {"votes": [0, 0], "better": [0, 0], "tier": [0, 0], "opposite": [0, 0]}
    known = {name: likely for name, likely in knowing(world).items() if len(votes[name]) >= ENOUGH}

    def add(part: str, name: str, passed: bool) -> None:
        right[part][0] += passed
        right[part][1] += 1
        if failed is not None and not passed:
            failed.setdefault(part, []).append(name)

    for name, own in votes.items():
        said = verdicts.get(name, {})
        add("votes", name, (said.get("up", 0), said.get("down", 0)) == (sum(v.value > 0 for v in own.values()), sum(v.value < 0 for v in own.values())))
    place = {evaluation.name: evaluation.place for evaluation in world.evaluations}
    for name, likely in known.items():
        worth, said = max(likely, key=lambda of: likely[of]), verdicts.get(name, {})
        if likely[worth] >= SURE:
            held_back = "floor" in (said.get("reasons") or ()) and (said.get("rank") or 0.0) * WORTH[worth] > 0
            add("tier", name, said.get("tier") == TIER[worth] or held_back)
            if worth != "ordinary":
                add("opposite", name, said.get("tier") != TIER["bad" if worth == "good" else "good"])
        for other, theirs in known.items():
            lead = (likely["good"] - likely["bad"]) - (theirs["good"] - theirs["bad"])
            if place[name] == place[other] and lead >= SURE:
                add("better", f"{name} over {other}", said.get("value", 0.0) > verdicts.get(other, {}).get("value", 0.0))
    return {part: (passed, total) for part, (passed, total) in right.items()}


def steady(world: World, readings: Mapping[int, Mapping[str, Mapping[str, Any]]], failed: list[str] | None = None) -> tuple[int, int]:
    """Of the evaluations with enough votes on which nobody has voted since the last reading: how many still have the verdict they had. ``readings``: day -> evaluation -> verdict."""
    writer, days, right, total = {evaluation.name: evaluation.writer for evaluation in world.evaluations}, sorted(readings), 0, 0
    for before, after in zip(days, days[1:]):
        for name in writer:
            own = [vote for vote in world.votes if vote.evaluation == name and vote.voter and vote.voter != writer[name] and vote.day <= after]
            if len({vote.voter for vote in own}) < ENOUGH or any(vote.day > before for vote in own):
                continue
            was, now = (readings[day].get(name, {}).get("tier") for day in (before, after))
            total += 1
            right += was == now and now is not None
            if failed is not None and (was != now or now is None):
                failed.append(f"{name} day {after}: {was} to {now}")
    return right, total


def play(world: World, write: Callable[[Evaluation], None], vote: Callable[[Vote], None], pass_day: Callable[[int], None]) -> None:
    """Day by day: the new evaluations, the votes, and then the server does its work."""
    by_day: dict[int, list[Evaluation | Vote]] = {}
    items: Sequence[Evaluation | Vote] = [*world.evaluations, *world.votes]
    for item in items:
        by_day.setdefault(item.day, []).append(item)
    for day in range(DAYS):
        for item in by_day.get(day, []):
            write(item) if isinstance(item, Evaluation) else vote(item)
        pass_day(day)
