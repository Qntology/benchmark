"""How far every improvement got on its way round the ring, and who can take it further.

The guards of this harness stand at the steps of a round. What is done outside a round passes none of them, and what a round had decided was not followed any
further. So a function was improved for days that no app calls (M-02, and the same function again three days later), a head was adopted that could not be given
away while the app that people install went on with its list of words (IL-028), and four changes of one night were measured by nobody, one of them with a loss
that a round would have asked about. Every improvement is therefore followed here from the code to the benchmark that is answered again:

    commit    a commit holds it
    app       an app calls the stage it changed
    main      the project has merged it, so others can name it
    above     every project whose code gets to it names a version that holds it
    back      the benchmarks that run over it were answered again with a version that holds it

Nothing of this is typed in. The ledger, the commits, the manifests and the logs of the runs say it. Where they do not say enough, the station counts as
reached: this module points at loose ends, it does not invent them.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import learned_parts, relay, ring
from .improvement_loop import read_loops
from .product_code import is_side_code

if TYPE_CHECKING:
    from .loop_state import World

HERE, USER = "here", "user"
STATIONS = ("commit", "app", "main", "above", "back")
NOT_CODE = (".md", ".toml", ".lock", ".yml", ".yaml", ".txt")
IN_VAIN = ("dropped in development", "reject")
EARLIER = timedelta(days=7)  # a round may have begun so long before its decision
RECENT = timedelta(days=30)  # what lies on a branch for longer is forgotten, not under way
SHOWN = 4  # commits that a line names; the others are counted
FORMAT = ("--no-merges", "--name-only", "--format=%x00%H%x1f%cI%x1f%s%x1f%b%x1e")


@dataclass(frozen=True)
class Commit:
    sha: str
    at: datetime
    subject: str
    undoes: str  # the commit it takes back, if it says so
    files: tuple[str, ...]


@dataclass(frozen=True)
class Stop:
    """A station that is not reached yet, and who can go on."""
    station: str
    who: str
    do: str


@dataclass(frozen=True)
class Way:
    """One decision and the stations it has not reached, the first one first."""
    loop_id: str
    axis: str
    stage: str
    held_by: str
    missing: tuple[Stop, ...]


@dataclass(frozen=True)
class Outside:
    """Commits that changed the code of a project and belong to no round."""
    project: str
    axis: str
    stages: tuple[str, ...]
    branches: tuple[str, ...]
    commits: tuple[Commit, ...]
    dropped: tuple[str, ...]  # of these a round has said already that they do not help

    def __str__(self) -> str:
        named = "; ".join(f"{commit.sha[:8]} {commit.subject}" for commit in self.commits[:SHOWN])
        more = f"; and {len(self.commits) - SHOWN} more" if len(self.commits) > SHOWN else ""
        about = f"{self.axis or self.project + ', no axis'}{' · ' + ', '.join(self.stages) if self.stages else ''}"
        text = f"{about}: {_count(len(self.commits))}{' on ' + ', '.join(self.branches) if self.branches else ''} that no round has measured ({named}{more})"
        return text + (f". {', '.join(sha[:8] for sha in self.dropped)} did not help in a round and is still in the code: take it back" if self.dropped else "")


@dataclass(frozen=True)
class Loose:
    """A stage where a score and what a user gets do not move together."""
    axis: str
    stage: str
    about: tuple[str, ...]
    do: str

    def __str__(self) -> str:
        return f"{self.axis} · {self.stage}{' (' + ', '.join(self.about) + ')' if self.about else ''}: {self.do}"


def _count(commits: int) -> str:
    return f"{commits} commit{'s' if commits != 1 else ''}"


def code(files: Iterable[str], side: Sequence[str] = ()) -> list[str]:
    """The files that can change what a product does: no documents, manifests, tests, examples or tools. What an app reads as data counts."""
    return [file for file in files if not file.endswith(NOT_CODE) and not is_side_code(file) and not file.startswith(tuple(side) or ("\0",))]


def _parse(said: str | None) -> list[Commit]:
    out = []
    for part in (said or "").split("\0")[1:]:
        head, _, files = part.partition("\x1e")
        sha, at, subject, body = head.split("\x1f", 3)
        undoes = re.search(r"This reverts commit ([0-9a-f]{40})", body)
        out.append(Commit(sha, datetime.fromisoformat(at), subject, undoes.group(1) if undoes else "", tuple(line for line in files.splitlines() if line)))
    return sorted(reversed(out), key=lambda commit: commit.at)  # git says the newest first, also of two that were made in the same second


def read(repo: Path, names: Iterable[str]) -> list[Commit]:
    """These commits, the oldest first. One name that is none, and there is nothing at all."""
    names = list(names)
    return _parse(ring._git(repo, "log", "--no-walk", *FORMAT, *names, "--")) if names else []


def branches(repo: Path) -> dict[str, str]:
    """Every checkout of the project on this machine: its branch, and the version it stands at. A profile names one of them; work goes on in all."""
    out = {}
    for block in (ring._git(repo, "worktree", "list", "--porcelain") or "").split("\n\n"):
        said = dict(line.partition(" ")[::2] for line in block.splitlines() if line)
        if said.get("HEAD") and said.get("worktree"):
            out[said.get("branch", "").removeprefix("refs/heads/") or Path(said["worktree"]).name] = said["HEAD"]
    return out


class Line:
    """The commits of one project, and which version holds which. ``rested``: the version at which everything had been measured when the ring rested last. Before
    the first rest that is what the project, or the user's fork of it, has on its main line, as nobody followed anything then."""

    def __init__(self, repo: Path, since: datetime, rested: str = ""):
        lines = ring.main_lines(repo)
        self.repo, self.merged, self.branches, self.known = repo, lines[0] if lines else "", branches(repo), [rested] if rested else lines
        self._below: dict[str, frozenset[str] | None] = {}
        heads = sorted({*self.branches.values(), *([self.merged] if self.merged else [])})
        self.commits = _parse(ring._git(repo, "log", f"--since={since.isoformat()}", *FORMAT, *heads, "--")) if heads else []

    def below(self, version: str) -> frozenset[str] | None:
        """Every commit that a version holds; None when this checkout does not know the version."""
        if version not in self._below:
            said = ring._git(self.repo, "rev-list", version, "--") if version else None
            self._below[version] = None if said is None else frozenset(said.split())
        return self._below[version]

    def lacks(self, version: str, commit: str) -> bool:
        """Whether it is certain that a version does not hold this commit."""
        below = self.below(version)
        return below is not None and commit not in below

    def new(self, commit: str) -> bool:
        """Whether a commit came after everything that counts as known."""
        return bool(self.known) and all(self.lacks(version, commit) for version in self.known)

    def where(self, commit: str) -> tuple[str, ...]:
        """The checkouts that hold a commit."""
        return tuple(name for name, head in self.branches.items() if commit in (self.below(head) or ()))


def axis_of(row: Mapping[str, Any]) -> str:
    """Of a decision with a round: whose round it was."""
    return Path(str(row["round"]["card"])).stem.rpartition("-R")[0]


class Journeys:
    """Everything that is followed, read once for one look at it."""

    def __init__(self, world: World, tracks: Mapping[str, Mapping[str, Any]], known: ring.Crates | None = None, now: datetime | None = None):
        self.world, self.tracks, self.known = world, tracks, known or ring.crates(world)
        rest = (ring.turns(world.base) or [{}])[-1]
        # What rounds took over since then; the decisions from before there were rounds name no files.
        self.rows = [row for row in read_loops(world.ledger)
                     if row.get("decision") in ("adopt", "fix") and (row.get("round") or {}).get("files") and str(row.get("created_at") or "") > str(rest.get("at") or "")]
        begun = [str(rest["at"])] if rest.get("at") else [row["created_at"] for row in self.rows]
        since = min(map(datetime.fromisoformat, begun)) - EARLIER if begun else (now or datetime.now(timezone.utc)) - RECENT
        self.lines = {project: Line(Path(profile["repo"]), since, str((rest.get("versions") or {}).get(project) or "")) for project, profile in world.profiles.items()}
        self.told = {row["loop_id"]: row for track in tracks.values() for row in track.get("history") or [] if row.get("loop_id")}
        self.late = {row["loop_id"] for track in tracks.values() for row in track.get("uncommitted") or []}
        self._ways: list[Way] | None = None
        self._outside: list[Outside] | None = None
        self._own: set[str] = set()  # the commits of decisions

    def _card(self, file: Any) -> dict[str, Any]:
        path = self.world.base / str(file or "?")
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    # ---- what a round decided

    def _commits_of(self, row: Mapping[str, Any], line: Line) -> tuple[list[Commit], str]:
        """The commits of a decision, and the version that holds all of it. A round that closes writes that version down (``held_by``). Of the older ones the files
        and the time tell: what was committed until the decision, or the first commit after it when the files were still lying there without one."""
        change = self._card(row["round"]["card"]).get("change") or {}
        files, at = set(row["round"]["files"]), datetime.fromisoformat(row["created_at"])
        before = line.below(str(change.get("base_commit") or "")) or frozenset()
        mine = [commit for commit in line.commits if files.intersection(commit.files) and commit.sha not in before]
        early, later = [commit for commit in mine if commit.at <= at], [commit for commit in mine if commit.at > at]
        own = later[:1] if row["loop_id"] in self.late or not early else early
        return own, str(self.told.get(row["loop_id"], {}).get("held_by") or (own[-1].sha if own else ""))

    def ways(self) -> list[Way]:
        """Every decision since the last rest, with the stations it has not reached."""
        if self._ways is None:
            uses = {project: ring.used_by(self.known, project) for project in self.world.profiles}
            pins = {project: ring.pins(Path(profile["repo"])) for project, profile in self.world.profiles.items()}
            self._ways = [self._follow(row, uses, pins) for row in self.rows if axis_of(row) in self.world.children]
        return self._ways

    def _follow(self, row: Mapping[str, Any], uses: Mapping[str, set[str]], pins: Mapping[str, Mapping[str, str]]) -> Way:
        axis, stage, told = axis_of(row), str(row["round"].get("stage") or ""), self.told.get(row["loop_id"], {})
        project = axis.partition(".")[0]
        line, missing = self.lines[project], []
        own, held = self._commits_of(row, line)
        self._own.update(commit.sha for commit in own)
        if not line.branches:  # the project is not on this machine, so nothing can be said
            return Way(row["loop_id"], axis, stage, "", ())
        if not held:
            missing.append(Stop("commit", HERE, "no commit holds it"))
        place = next((one["code"] for one in self.world.children[axis]["flow"] if one["stage"] == stage), "")
        if place and not self.world.ways(axis)[stage]:
            missing.append(Stop("app", HERE, f"no app calls {stage}"))
        elif parts := [part for part in learned_parts.only_here(self.world) if part["axis"] == axis]:
            missing.append(Stop("app", HERE, f"it was measured with {learned_parts.names(parts)}, which only this machine has"))
        if not held:
            return Way(row["loop_id"], axis, stage, "", tuple(missing))
        waits = line.lacks(line.merged, held)
        if waits:
            missing.append(Stop("main", USER, f"only on this machine ({', '.join(line.where(held)) or held[:8]}); push and merge are the user's to decide"))
        crates = {name for file in row["round"]["files"] if (name := self.known.of(project, file))}
        for other in self.world.profiles:
            version = pins[other].get(project, "")
            if other != project and version and line.lacks(version, held) and crates & uses[other] and self.world.products.gets_to(other, project, place):
                missing.append(Stop("above", USER if waits else HERE, f"{other} calls it and names {project} {version[:8]}, which does not hold it"))
        for key, version in self._answered_with(project):
            if line.lacks(version, held) and (relay.asked(key, told.get("asked_by") or []) or relay.runs_over(self.world.benchmarks, key, axis, told.get("changed") or [stage])):
                missing.append(Stop("back", HERE, f"{key} was answered with {project} {version[:8]}, which does not hold it"))
        return Way(row["loop_id"], axis, stage, held, tuple(missing))

    def _answered_with(self, project: str) -> list[tuple[str, str]]:
        """Every relay that was run, and the version of the project that answered then."""
        seen = {key: ((track.get("seen") or {}).get("versions") or {}).get(project) for key, track in self.tracks.items() if key in self.world.axes and relay.is_parent(key)}
        return [(key, version) for key, version in seen.items() if version]

    def wanted(self, project: str, other: str) -> list[str]:
        """The improvements of another project that this one calls, and that the version it names does not hold. A pin may be behind and nothing be lost by it."""
        return [way.loop_id for way in self.ways() if way.axis.startswith(other + ".") and any(stop.station == "above" and stop.do.startswith(f"{project} ") for stop in way.missing)]

    def owed(self) -> dict[str, list[str]]:
        """Relay -> the decisions it has not seen yet, whatever was or was not said to it when they were taken."""
        out: dict[str, list[str]] = {}
        for way in self.ways():
            for stop in way.missing:
                if stop.station == "back":
                    out.setdefault(stop.do.split(" ", 1)[0], []).append(way.loop_id)
        return out

    # ---- what no round has seen

    def _axis_for(self, project: str, files: Sequence[str]) -> tuple[str, tuple[str, ...]]:
        """Whose change it is: the axis that may change most of these files, and among equals the one with more of its stages in them."""
        best, whose = (0, 0), ("", ())
        for key, axis in self.world.children.items():
            if key.startswith(project + "."):
                stages = tuple(stage["stage"] for stage in axis["flow"] if stage["code"].partition("::")[0] in files)
                rank = (sum(file.startswith(tuple(axis["paths"])) for file in files), len(stages))
                if rank[0] and rank > best:
                    best, whose = rank, (key, stages)
        return whose

    def _in_hand(self, project: str, commit: Commit) -> bool:
        """Whether an open round is about this commit: its card names the commit, or files of it and a version from before it."""
        for key, track in self.tracks.items():
            change = (self._card(track["round"]["card"]).get("change") or {}) if key.startswith(project + ".") else {}
            before = self.lines[project].below(str(change.get("base_commit") or ""))
            if commit.sha in (change.get("commits") or []) or before is not None and commit.sha not in before and set(change.get("files") or []) & set(commit.files):
                return True
        return False

    def outside(self) -> list[Outside]:
        """What was changed and passed no guard. The next change is built on it as if it had been measured."""
        if self._outside is None:
            self.ways()  # which commits belong to a decision
            useless = {sha for track in self.tracks.values() for row in track.get("history") or [] if row.get("decision") in IN_VAIN for sha in row.get("commits") or []}
            found: dict[tuple[str, str, tuple[str, ...]], tuple[dict[str, None], list[Commit]]] = {}
            for project, line in self.lines.items():
                side = tuple(self.world.profiles[project].get("side_code") or ())
                loose = {commit.sha: commit for commit in line.commits if line.new(commit.sha) and commit.sha not in self._own and code(commit.files, side)}
                gone = {sha for commit in loose.values() if commit.undoes in loose for sha in (commit.sha, commit.undoes)}  # taken back before anybody built on it
                for commit in loose.values():
                    if commit.sha in gone or commit.sha not in useless and self._in_hand(project, commit):
                        continue
                    axis, stages = self._axis_for(project, code(commit.files, side))
                    row = found.setdefault((project, axis, line.where(commit.sha)), ({}, []))
                    row[0].update(dict.fromkeys(stages))
                    row[1].append(commit)
            self._outside = [Outside(project, axis, tuple(stages), where, tuple(commits), tuple(commit.sha for commit in commits if commit.sha in useless))
                             for (project, axis, where), (stages, commits) in found.items()]
        return self._outside

    # ---- where a score and an app part

    def unconnected(self) -> list[Loose]:
        """Where a score was made with what no user has, where an app would gain and does not call it, and where nobody knows whether app and benchmark do the same."""
        out: dict[tuple[str, str], Loose] = {}

        def add(axis: str, stage: str, about: str, do: str) -> None:
            before = out.get((axis, stage))
            out[axis, stage] = Loose(axis, stage, (*(before.about if before else ()), about), before.do if before else do)

        for part in learned_parts.only_here(self.world):
            add(part["axis"], part["stage"], Path(part["file"]).name, f"it was measured with a learned part that only this machine has. A user gets what the app does without it: {part['without']}. "
                                                                      "Put the part into the program, or among the downloads of the app (to publish it is the user's to decide), and measure without it too")
        for way in self.ways():
            if way.stage in self.lonely(way.axis):
                add(way.axis, way.stage, way.loop_id, "it was made better and no app calls it. Connect it, or say in no_app why it should stay so")
        for name, bench in self.world.benchmarks.items():
            if bench.get("resting") or bench.get("no_app"):
                continue
            as_in_app = {leg for way in (bench.get("ways") or {}).values() if way.get("app") for leg in way.get("legs") or []}
            for leg, row in relay.legs(self.world.benchmarks, name).items():
                stage = self._stage(row.get("axis"), row.get("stage"))
                if not stage or stage.get("no_app") or stage.get("asks_user") or row.get("state") not in (relay.CALLED, relay.TEST):
                    continue
                belongs = f"; it belongs at {stage['wire_at']}" if stage.get("wire_at") else ""
                if self.world.ways(row["axis"])[row["stage"]]:
                    if leg not in as_in_app:
                        add(row["axis"], row["stage"], leg, "an app gets there too, but nobody knows whether it does what is measured: what it hands over and its settings may be others. "
                                                            "Answer it once more the way the app does it, as a way with \"app\": true")
                elif row["state"] == relay.CALLED:
                    add(row["axis"], row["stage"], leg, f"the parent calls it, so its score rises and no app gets better. Let an app call the same code{belongs}")
                else:
                    add(row["axis"], row["stage"], leg, f"only a test program answers, and no app calls the code of this stage{belongs}")
        for axis, about in self.world.children.items():
            for stage in about["flow"]:
                for copy in self.world.products.copies(axis.partition(".")[0], stage["code"]):
                    add(axis, stage["stage"], copy, "this project does the same work with a function of its own, so no repair of this stage gets there. Compare both on the same cases, "
                                                    "and let the better one be the shared one")
        return list(out.values())

    def lonely(self, axis: str) -> list[str]:
        """The stages of an axis that no app calls, without a word in the profile why (``no_app``) or what the user has to decide first (``asks_user``).
        ``first_broken`` names one of them only when nothing before it fails."""
        if axis not in self.world.children:
            return []
        ways = self.world.ways(axis)
        return [stage["stage"] for stage in self.world.children[axis]["flow"] if not ways[stage["stage"]] and not stage.get("no_app") and not stage.get("asks_user")]

    def _stage(self, axis: Any, name: Any) -> Mapping[str, Any]:
        return next((stage for stage in (self.world.children.get(axis) or {}).get("flow") or [] if stage["stage"] == name), {})

    def for_the_user(self) -> list[str]:
        """What nobody here may decide: push and merge, whether an app gets a work that none has yet, and what a stage has to know before it can be connected."""
        out = []
        for project, line in self.lines.items():
            ways = [way for way in self.ways() if way.axis.startswith(project + ".") and any(stop.station == "main" for stop in way.missing)]
            loose = [work for work in self.outside() if work.project == project and any(line.lacks(line.merged, commit.sha) for commit in work.commits)]
            if ways or loose:
                heads = dict.fromkeys([name for way in ways for name in line.where(way.held_by)] + [name for work in loose for name in work.branches])
                what = [", ".join(way.loop_id for way in ways)] * bool(ways) + [f"{_count(sum(len(work.commits) for work in loose))} without a decision"] * bool(loose)
                out.append(f"{project}: {' and '.join(what)}, only on this machine ({', '.join(heads)}); others get it after a push and a merge")
        out += [f"{name}: no app does this work yet ({bench['no_app']}); whether one gets it is the user's to decide"
                for name, bench in self.world.benchmarks.items() if bench.get("no_app") and not bench.get("resting")]
        asked: dict[tuple[str, str], list[str]] = {}
        for axis, about in self.world.children.items():
            for stage in about["flow"]:
                if stage.get("asks_user") and not self.world.ways(axis)[stage["stage"]]:
                    asked.setdefault((axis, str(stage["asks_user"])), []).append(stage["stage"])
        return out + [f"{axis} · {', '.join(stages)}: {question}" for (axis, question), stages in asked.items()]

    def numbers(self) -> dict[str, int]:
        """How many improvements arrived, and how many loose ends there are."""
        ways = self.ways()
        return {"improvements": len(ways), "in_app": sum(not {"commit", "app"} & {stop.station for stop in way.missing} for way in ways), "arrived": sum(not way.missing for way in ways),
                "outside": sum(len(work.commits) for work in self.outside()), "unconnected": len(self.unconnected())}

    def report(self) -> list[str]:
        """The whole way of everything, for ``loop.py journey``."""
        ways = self.ways()
        out = [f"{len(ways)} improvements since the ring rested last; {sum(not way.missing for way in ways)} went all the way: {', '.join(STATIONS)}"]
        for station in STATIONS:
            here = [way for way in ways if way.missing and way.missing[0].station == station]
            out += [f"stop at {station}: {len(here)}"] * bool(here) + [f"  {way.loop_id} {way.axis} · {way.stage}: " + "; ".join(stop.do for stop in way.missing) for way in here]
        lonely = [f"{axis}: {', '.join(stages)}" for axis in self.world.children if (stages := self.lonely(axis))]
        for title, rows in (("changed outside every round", self.outside()), ("the score and what a user gets do not move together", self.unconnected()),
                            ("stages that no app calls", lonely), ("waits for the user", self.for_the_user())):
            out += [f"{title}:"] * bool(rows) + [f"  {row}" for row in rows]
        return out
