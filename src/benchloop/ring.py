"""The three projects are a ring, and improvement goes around it until nothing gets better any more.

premium-discount lends its measures to louis-vision and borrows the eye back for its own app and its vision evaluator;
logis-center borrows from both; the benchmarks put all three together. As projects they are a circle. As crates they are
not (cargo would refuse that), so the circle can be walked: every crate has a *level*, the number of times the project
changes on the way down from it. A repair is carried up level by level, a failure is handed down, and where they meet the
ring turns once more.

What keeps a circle from running for ever, or from praising itself:

* it rests when no pin is behind, nobody waits to look again, no inbox is open, no round is half done and nothing was changed without one,
* a failure never comes back to an axis it has been at: then it belongs to two of them, and needs a scenario of both,
* an axis that looked again ``AROUND`` times in one turn because of the others, and lost something on the way, stops: two repairs undo each other,
* what is measured never changes together with the measure: yesterday's judge has to agree with today's,
* everything one project lends to another has somebody who answers for it.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import relay
from .scenario_run import sha256

if TYPE_CHECKING:
    from .loop_state import World

AROUND = 3  # there are three projects: after three looks for the same turn everybody has been asked
NO_CODE = ("tests", "examples", "benches")
KEPT = "harness/judges"  # copies of the judges of closed turns, on this machine only


@dataclass
class Crates:
    """The crates of the products and what they stand on, without tools, adapters and vendored code."""
    home: dict[str, tuple[str, str]]                       # name -> project, folder
    needs: dict[str, set[str]]
    _levels: dict[str, int] = field(default_factory=dict)

    def level(self, name: str) -> int:
        if name not in self._levels:
            self._levels[name] = 0  # cargo allows no circle; this only keeps a broken manifest from running for ever
            self._levels[name] = max((self.level(below) + (self.home[below][0] != self.home[name][0]) for below in self.needs[name]), default=0)
        return self._levels[name]

    def below(self, names: Iterable[str]) -> set[str]:
        """The crates and all they stand on."""
        todo = list(names)
        seen = set(todo)
        while todo:
            new = self.needs[todo.pop()] - seen
            seen |= new
            todo += new
        return seen

    def lent(self) -> dict[str, set[str]]:
        """Crate -> the crates of other projects that use it directly."""
        out: dict[str, set[str]] = defaultdict(set)
        for name, needs in self.needs.items():
            for below in needs:
                if self.home[below][0] != self.home[name][0]:
                    out[below].add(name)
        return dict(out)

    def circles(self) -> list[tuple[str, str]]:
        """Pairs of projects that use each other."""
        uses = {(self.home[user][0], self.home[name][0]) for name, users in self.lent().items() for user in users}
        return sorted((one, other) for one, other in uses if one < other and (other, one) in uses)

    def of(self, project: str, path: str) -> str | None:
        """The crate a file belongs to: the innermost folder that holds it."""
        found = [(len(folder), name) for name, (owner, folder) in self.home.items() if owner == project and (folder == "." or path.startswith(folder + "/"))]
        return max(found)[1] if found else None


def crates(world: World) -> Crates:
    found = world.products.crates()
    home = {name: (project, folder) for (project, folder), (name, _) in found.items()}
    return Crates(home, {name: {need for need in needs if need in home and need != name} for name, needs in found.values()})


def stage_crates(world: World, known: Crates, key: str) -> set[str]:
    if relay.is_parent(key):
        return set()  # a relay has no code of its own but the choice of the way
    project = key.partition(".")[0]
    return {name for stage in world.axes[key]["flow"] if (name := known.of(project, stage["code"].partition("::")[0]))}


def axis_level(world: World, known: Crates, key: str, way: tuple[str, ...] = ()) -> int:
    """How high an axis stands: as high as its highest stage and as the axes it stands on. The app of premium-discount is above louis-vision, its measures are below,
    and a benchmark is above everything it puts together."""
    if key in way:
        return 0
    below = [axis_level(world, known, other, (*way, key)) + relay.is_parent(key) for other in world.axes[key].get("relies_on") or [] if other in world.axes]
    return max([known.level(name) for name in stage_crates(world, known, key)] + below, default=0)


def owners(world: World, known: Crates, crate: str) -> list[str]:
    """Who answers for a crate: the axes that may change it, or the axis its profile names for one that makes no choice of its own."""
    project, folder = known.home[crate]
    may = [key for key, axis in world.children.items() if key.startswith(project + ".") and any((folder + "/").startswith(path) or path.startswith(folder + "/") for path in axis.get("paths") or [])]
    named = ((world.profiles[project].get("lends") or {}).get(crate) or {}).get("seen_in")
    return may or ([named] if named else [])


def problems(world: World) -> list[str]:
    """Seams of the ring nobody answers for, and relations that would never come to rest."""
    known, out = crates(world), []
    lent = known.lent()
    for crate, users in sorted(lent.items()):
        if not owners(world, known, crate):
            out.append(f"{known.home[crate][0]} lends {crate} to {', '.join(sorted({known.home[user][0] for user in users}))}, and no axis answers for it: "
                       "add it to the paths of an axis, or to `lends` of the profile with the axis whose scenario shows when it fails")
    for project, profile in world.profiles.items():
        for crate, row in (profile.get("lends") or {}).items():
            if crate not in lent or known.home[crate][0] != project:
                out.append(f"{project}.lends: {crate} is lent to nobody")
            if row.get("seen_in") not in world.children or not str(row.get("why") or "").strip():
                out.append(f"{project}.lends.{crate}: name an axis in seen_in and say in why it needs no axis of its own")
    for key, axis in world.children.items():
        mine = stage_crates(world, known, key)
        for below in (other for other in axis.get("relies_on") or [] if other in world.axes):
            theirs = stage_crates(world, known, below)
            if mine and theirs and mine & known.below(theirs) - theirs and not theirs & known.below(mine):
                out.append(f"{key} is said to stand on {below}, but in the code it is the other way round: {', '.join(sorted(theirs))} uses {', '.join(sorted(mine & known.below(theirs)))}")
    if circle := _circle({key: [below for below in axis.get("relies_on") or [] if below in world.axes] for key, axis in world.axes.items()}):
        out.append(f"a circle would never come to rest: {' -> '.join(circle)}. Split the axis that is at both ends")
    return out


def _circle(edges: Mapping[str, Iterable[str]]) -> list[str]:
    done: set[str] = set()

    def walk(node: str, way: list[str]) -> list[str]:
        if node in way:
            return [*way[way.index(node):], node]
        if node in done:
            return []
        for below in edges.get(node) or []:
            if found := walk(below, [*way, node]):
                return found
        done.add(node)
        return []

    return next((found for start in edges if (found := walk(start, []))), [])


def _git(repo: Path, *command: str) -> str | None:
    """What git says, or None when it cannot answer."""
    run = subprocess.run(["git", "-C", str(repo), *command], capture_output=True, encoding="utf-8", errors="replace", check=False)
    return run.stdout if run.returncode == 0 else None


def pins(repo: Path, version: str = "HEAD") -> dict[str, str]:
    """Which version of the others the project names in its manifests. Two versions of one project are an error of the project's own check."""
    text = _git(repo, "grep", "-hE", "Qntology/.*rev", version, "--", "*Cargo.toml") or ""
    return {project: rev for project, rev in relay.PINNED.findall(text)}


def used_by(known: Crates, project: str) -> set[str]:
    """The crates of a project and all they stand on."""
    return known.below(name for name, (owner, _) in known.home.items() if owner == project)


def _changed(world: World, known: Crates, project: str, other: str, old: str, new: str) -> list[str] | None:
    """Which crates this project stands on changed between two versions of another one. None when a version is not in the checkout."""
    files = _git(Path(world.profiles[other]["repo"]), "diff", "--name-only", old, new)
    if files is None:
        return None
    code = [path for path in files.splitlines() if not path.endswith(".md") and not any(part in NO_CODE for part in path.split("/"))]
    return sorted({name for path in code if (name := known.of(other, path))} & used_by(known, project))


def behind(world: World, known: Crates | None = None) -> list[tuple[str, str, list[str]]]:
    """Projects whose pins do not hold what changed below them: who, of whom, and which of the crates they use."""
    known, out = known or crates(world), []
    for project, profile in world.profiles.items():
        for other, rev in pins(Path(profile["repo"])).items():
            if other not in world.profiles or other == project:
                continue
            changed = _changed(world, known, project, other, rev, "HEAD")
            if changed is None:
                out.append((project, other, [f"the version {rev[:8]} is not in the checkout"]))
            elif changed:
                out.append((project, other, changed))
    return out


def main_lines(repo: Path) -> list[str]:
    """The main lines of the remotes as this checkout saw them last. In a fork the project it was forked from comes first: that one the manifests name."""
    names = [f"refs/remotes/{name}" for name in ("upstream/main", "upstream/master", "origin/main", "origin/master")]
    said = _git(repo, "for-each-ref", "--format=%(refname) %(objectname)", *names) or ""  # one question for all four: every look at the ring asks it for every project
    found = dict(line.split() for line in said.splitlines())
    return [found[name] for name in names if name in found]


def merged(repo: Path) -> str:
    """The version that others can fetch. Empty where there is no remote."""
    return next(iter(main_lines(repo)), "")


def can_name(world: World, known: Crates, project: str, other: str) -> tuple[str, str]:
    """The version of the other project that this one could name, if it brings anything new, and who has to name it first.

    A manifest names what others can fetch: a commit that was never pushed cannot be named, and for a day the first line of ``next`` asked for just that
    (2026-12-26). Without a remote every commit will do. And one build holds one version of a library: logis-center hands a head of premium-discount to
    louis-vision, so it can follow only when a version of louis-vision that can be fetched names the same premium-discount."""
    mine, repo = pins(Path(world.profiles[project]["repo"])), Path(world.profiles[other]["repo"])
    rev, newest = mine.get(other), merged(repo) or (_git(repo, "rev-parse", "HEAD") or "").strip()
    if not rev or not newest or _git(repo, "merge-base", "--is-ancestor", rev, newest) is None or not _changed(world, known, project, other, rev, newest):
        return "", ""
    for third in mine:
        if third in world.profiles and third not in (project, other):
            place = Path(world.profiles[third]["repo"])
            if pins(place, merged(place) or "HEAD").get(other, newest) != newest:
                return newest, third
    return newest, ""


def turns(base: Path) -> list[dict[str, Any]]:
    file = base / "harness" / "ring.jsonl"
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()] if file.is_file() else []


def state(world: World, tracks: Mapping[str, Mapping[str, Any]], known: Crates | None = None) -> dict[str, Any]:
    """Where the ring stands. It rests only when nobody has anything left to look at because of somebody else."""
    since = (turns(world.base) or [{"at": ""}])[-1]["at"]
    from . import journey
    from .improvement_loop import read_loops
    known = known or crates(world)
    journeys = journey.Journeys(world, tracks, known)
    changes = [row["loop_id"] for row in read_loops(world.ledger) if row.get("decision") in ("adopt", "fix") and str(row.get("created_at") or "") > since]
    waiting = {key: [row["because"] for row in track.get("recheck") or []] + [row["from"] for row in track.get("inbox") or []] for key, track in tracks.items()}
    found = {
        "turn": len(turns(world.base)) + 1,
        "changes": changes,
        "behind": behind(world, known),
        "waiting": {key: why for key, why in waiting.items() if why},
        "open_rounds": [key for key, track in tracks.items() if track["step"] in ("change", "compare", "decide", "close")],
        "outside": [str(work) for work in journeys.outside()],
        # Who was called and has run something since has looked, by the clock. With which version it was answered says whether it saw the repair.
        "unseen": [f"{way.loop_id}: {stop.do}" for way in journeys.ways() for stop in way.missing if stop.station in ("above", "back")],
    }
    found["nameable"] = {(project, other): can_name(world, known, project, other) for project, other, _ in found["behind"]}
    return {**found, "rests": not any(found[part] for part in ("behind", "waiting", "open_rounds", "outside", "unseen"))}


def took_away(base: Path, key: str) -> bool:
    """Whether a run of this axis in this turn of the ring lost something that the one before it had. Where that cannot be told it counts as so."""
    file, since = base / "ledger" / "nn_test_runs.jsonl", str((turns(base) or [{"at": ""}])[-1]["at"])
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()] if file.is_file() else []
    runs = [row["stages"] for row in rows if row.get("family") == key and row.get("stages") and str(row.get("recorded_at") or "") > since]
    return len(runs) < 2 or any(stage in now and now[stage][1] == was[1] and now[stage][0] < was[0] for before, now in zip(runs, runs[1:]) for stage, was in before.items())


def looked_again(track: dict[str, Any], because: str, today: str, lost: bool = True) -> None:
    """Somebody else changed what this axis stands on. After ``AROUND`` times in one turn two repairs undo each other, if anything was ``lost`` on the way: an axis
    that only rose with every repair below it was about to be stopped as one that turns in place (logis-center.search, 123 to 130 of 136)."""
    track["around"] = [*(track.get("around") or []), because]
    if len(track["around"]) > AROUND and lost:
        track["parked"] = {"waits_for": "new-approach", "since": today,
                           "why": f"the ring turns in place: {track['axis']} had to look again {len(track['around'])} times in one turn ({', '.join(track['around'])}). "
                                  "Two repairs undo each other; make one scenario that holds both"}


def passed_on(track: Mapping[str, Any], about: str) -> Mapping[str, Any] | None:
    """Which request ``about`` means: the one nobody made a check of yet, then the one this round works for."""
    inbox, now = track.get("inbox") or [], (track.get("round") or {}).get("for") or []
    rows = [*(row for row in inbox if not row.get("check")), *now, *(row for row in inbox if row.get("check"))]
    return next((row for row in rows if not about or row["from"] == about), None) if about != "nothing" else None


def trail(source: str, track: Mapping[str, Any], target: str, about: str) -> list[str]:
    """Where a failure has been. Raises when it would come back: then it belongs to the seam between two axes and to none of them alone."""
    items = [*((track.get("round") or {}).get("for") or []), *(track.get("inbox") or [])]
    if about and about != "nothing" and not any(item["from"] == about for item in items):
        raise ValueError(f"{source} has nothing from {about}; it has: {', '.join(item['from'] for item in items) or 'nothing'}")
    if len(items) > 1 and not about:
        raise ValueError(f"say with --about which of these it is, or --about nothing: {', '.join(item['from'] for item in items)}")
    mine = passed_on(track, about)
    way = [*(mine.get("trail") or [mine["from"]] if mine else []), source]
    if target in way:
        raise ValueError(f"this failure has been at {target} already: {' -> '.join([*way, target])}. It belongs to neither alone. "
                         f"Write one scenario that goes through {source} and {target} together, as a leg of a relay, and hand that down")
    return way


def last_judge(base: Path) -> tuple[dict[str, Any], Path | None]:
    """The last closed turn that had a judge, and its program, if this machine has it. The programs are not in git: on another machine it is built from
    the version that rested, and counts if it says word for word what the kept one said (``judge_says``)."""
    for row in reversed(turns(base)):
        if row.get("judge"):
            file = base / KEPT / f"{row['judge'][:12]}{Path(row['judge_name']).suffix}"
            same = file.is_file() and (sha256(file) == row["judge"] or bool(row.get("judge_says")) and says(file) == row["judge_says"])
            return row, file if same else None
    return {}, None


def says(judge: Path) -> str:
    """A fingerprint of what a judge answers to a few comparisons whose outcome is known: the same on every machine, unlike the program."""
    from .judge import JudgeMissing, ask
    cases = [f"c{number:02d}" for number in range(40)]
    before = {case: 0.5 + (number * 7 % 10) / 100 for number, case in enumerate(cases)}
    moved = ({case: value + step + (number * 3 % 5 - 2) / 200 for number, (case, value) in enumerate(before.items())} for step in (0.05, 0.0, -0.05))
    groups = {case: f"g{number // 8}" for number, case in enumerate(cases)}
    try:
        answers = ask([{"ask": "gain", "before": before, "after": after, "slice": {}, "group": group} for after in moved for group in ({}, groups)], judge)
    except (JudgeMissing, OSError, ValueError):
        return ""  # not a program that can be asked
    return hashlib.sha256(json.dumps([answer.get("verdict") for answer in answers]).encode()).hexdigest()


def both_judges(base: Path, today: Path) -> list[Path]:
    """Who has to agree: today's judge, and yesterday's when the measure itself was changed since."""
    row, old = last_judge(base)
    if not row or row["judge"] == sha256(today):
        return [today]
    if old is None:
        made = (row.get("versions") or {}).get("premium-discount") or "the version that rested"
        raise ValueError(f"the judge changed since turn {row['turn']} of the ring, and the judge of that turn is not on this machine. Build it from premium-discount {made[:12]} "
                         f"and put it at {KEPT}/{row['judge'][:12]}{Path(row['judge_name']).suffix}")
    return [today, old]


def close(world: World, tracks: Mapping[str, dict[str, Any]], learned: str, judge: Path | None, now: datetime | None = None) -> dict[str, Any]:
    """The ring rests: keep which versions rested, what every axis reached and the judge that said so. Refused while anything is open or got worse."""
    found = state(world, tracks)
    if not learned.strip():
        raise ValueError("say what this turn of the ring taught")
    if not found["rests"]:
        raise ValueError("the ring does not rest yet:\n" + "\n".join(describe(found)))
    if not found["changes"]:
        raise ValueError("nothing changed since the last turn, so there is nothing to close. Make a world harder, or look what the benchmarks lose by the way they are put together")
    seen = {key: {stage: list(result) for stage, result in ((track.get("seen") or {}).get("stages") or {}).items()} for key, track in tracks.items()}
    before = (turns(world.base) or [{}])[-1].get("seen") or {}
    worse = [f"{key} {stage}: {was[0]} -> {seen[key][stage][0]} of {was[1]}" for key, stages in before.items() for stage, was in stages.items()
             if stage in seen.get(key, {}) and seen[key][stage][1] == was[1] and seen[key][stage][0] < was[0]]
    if worse:
        raise ValueError("something is worse than when the ring rested last:\n" + "\n".join(worse))
    row: dict[str, Any] = {"turn": found["turn"], "at": (now or datetime.now(timezone.utc)).isoformat(), "changes": found["changes"],
                           "versions": {project: (_git(Path(profile["repo"]), "rev-parse", "HEAD") or "").strip() for project, profile in world.profiles.items()},
                           "seen": seen, "learned": learned}
    if judge:
        mark = sha256(judge)
        keep = world.base / KEPT / f"{mark[:12]}{judge.suffix}"
        keep.parent.mkdir(parents=True, exist_ok=True)
        if not keep.is_file():
            shutil.copy2(judge, keep)
        row |= {"judge": mark, "judge_name": judge.name, "judge_says": says(judge)}
    file = world.base / "harness" / "ring.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    for track in tracks.values():
        track.pop("around", None)
    return row


def describe(found: Mapping[str, Any]) -> list[str]:
    lines = [f"turn {found['turn']} of the ring: {len(found['changes'])} changes since the last rest" + (f" ({', '.join(found['changes'])})" if found["changes"] else "")]
    for project, other, changed in found["behind"]:
        now, first = (found.get("nameable") or {}).get((project, other)) or ("", "")
        lines.append(f"  behind: {project} names an older {other}; changed since: {', '.join(changed)}"
                     + (f" ({now[:8]} can be named when {first} names it)" if first else f" ({now[:8]} can be named now)" if now
                        else " (the newer one is only on this machine: the user decides about push and merge)"))
    lines += [f"  has to look again: {key} because of {', '.join(why)}" for key, why in found["waiting"].items()]
    lines += [f"  open round: {key}" for key in found["open_rounds"]]
    lines += [f"  outside every round: {work}" for work in found.get("outside") or []]
    lines += [f"  not seen above yet: {text}" for text in found.get("unseen") or []]
    return lines + (["  the ring rests"] if found["rests"] else [])


def show(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """The ring as the code has it: levels, circles, seams, and where the turn stands."""
    known = crates(world)
    at: dict[int, list[str]] = defaultdict(list)
    for key in world.axes:
        at[axis_level(world, known, key)].append(key)
    lines = [f"level {level}: {', '.join(keys)}" for level, keys in sorted(at.items())]
    lines += [f"{one} and {other} use each other" for one, other in known.circles()]
    lent = known.lent()
    lines.append(f"{len(lent)} crates are lent from one project to another; without anybody who answers for them: {sum(not owners(world, known, crate) for crate in lent)}")
    return lines + describe(state(world, tracks, known))


def numbers(world: World) -> dict[str, int]:
    known = crates(world)
    lent = known.lent()
    return {"seams": len(lent), "seams_owned": sum(bool(owners(world, known, crate)) for crate in lent), "ring_turns": len(turns(world.base))}
