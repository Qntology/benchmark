"""Benchmarks as relays: the three projects solve one together, and every leg belongs to a stage of one of them.

``HARNESS.md`` describes the structure, ``benchmarks/<name>.json`` holds the legs as data. A relay is run and counted leg
by leg; the first leg that breaks is handed down to the axis that owns it. There it becomes a check of an N:N scenario
and is repaired. Nothing is repaired here, and a relay never decides whose turn it is.

A leg is only as good as its state: ``앱`` (an app answers this way), ``시험`` (only a test program does), ``후보`` (the
code is there but not in this relay), ``없음`` (to be made). Repairing an axis moves a benchmark only over legs of an app.
"""
from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import round_card

if TYPE_CHECKING:
    from .loop_state import World

APP, STATES = "앱", ("앱", "시험", "후보", "없음")
PINNED = re.compile(r'Qntology/([\w-]+?)(?:\.git)?"\s*,\s*rev\s*=\s*"([0-9a-f]{40})"')
VERSION = re.compile(r"(?m)^VERSION ([\w-]+) ([0-9a-f]{40})(?: with (\d+) changed files)?$")
ROW = re.compile(r"(?m)^\| `([\w-]+\.\d+)` \| ([^|]+?) · ([^|]+?) \| ([^|]*?) \|(?: ([^|]*?) \|)?\s*$")
CASE = re.compile(r"https?://|\b[0-9a-f]{12,}\b")  # an address or a number of a case: a kind of failure has neither


def legs(benchmarks: Mapping[str, Mapping[str, Any]], name: str) -> dict[str, dict[str, Any]]:
    """The legs of a benchmark by their name, in the order in which a failure is looked for."""
    return {f"{name}.{number}": dict(leg) for number, leg in enumerate(benchmarks[name].get("legs") or [], 1)}


def every_leg(benchmarks: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {leg: row for name in benchmarks for leg, row in legs(benchmarks, name).items()}


def flow(world: World, name: str) -> list[dict[str, Any]]:
    """The legs in the form of the stages of an axis, so that the same evidence and the same checks serve both."""
    out = []
    for leg in legs(world.benchmarks, name).values():
        stage = next(stage for stage in world.axes[leg["axis"]]["flow"] if stage["stage"] == leg["stage"])
        out.append({"stage": leg.get("counted_as") or leg["stage"], "trace": stage.get("trace") or [], "substitute": stage.get("substitute") or []})
    return out


def problems(world: World) -> list[str]:
    """Where the legs, the profiles and the four documents do not say the same."""
    out: list[str] = []
    known = every_leg(world.benchmarks)
    for name, leg in known.items():
        stages = [stage["stage"] for stage in (world.axes.get(leg.get("axis") or "") or {}).get("flow") or []]
        if leg.get("stage") not in stages:
            out.append(f"{name}: {leg.get('axis')} · {leg.get('stage')} is not a stage of a profile")
        elif leg.get("state") == APP and not world.ways(leg["axis"])[leg["stage"]]:
            out.append(f"{name} is said to be answered by an app, but no app gets to {leg['axis']} · {leg['stage']}")
        out += [f"{name}: say how the truth of this leg is known"] if not str(leg.get("truth") or "").strip() else []
        out += [f"{name}: the state is one of {', '.join(STATES)}"] if leg.get("state") not in STATES else []
    for name, bench in world.benchmarks.items():
        if bench.get("legs") and not bench.get("answered_by"):
            out.append(f"benchmarks/{name}.json: answered_by: say which project's app answers, or that a test program does")
    parent = world.base / "HARNESS.md"
    if not known or not parent.is_file():
        return out + ([] if not known else ["HARNESS.md is missing, and it is what says why there are legs"])
    out += _differ("HARNESS.md", parent.read_text(encoding="utf-8"), known, with_state=True)
    for project, profile in world.profiles.items():
        file, mine = Path(profile["repo"]) / "HARNESS.md", {name: leg for name, leg in known.items() if leg["axis"].startswith(project + ".")}
        if file.is_file():
            out += _differ(f"{project}/HARNESS.md", file.read_text(encoding="utf-8"), mine, with_state=False)
    return out


def _differ(where: str, text: str, known: Mapping[str, Mapping[str, Any]], with_state: bool) -> list[str]:
    said = {name: (axis.strip(), stage.strip(), (state or "").split(".")[0].split()[:1]) for name, axis, stage, _, state in ROW.findall(text)}
    out = [f"{where} does not have {name}" for name in known if name not in said]
    out += [f"{where} has {name}, the benchmarks do not" for name in said if name not in known]
    for name, leg in known.items():
        axis, stage, state = said.get(name) or (None, None, [])
        if axis is not None and (not leg["axis"].endswith("." + axis.rpartition(".")[2]) or stage != leg["stage"]):
            out.append(f"{where}: {name} belongs to {leg['axis']} · {leg['stage']}, not to {axis} · {stage}")
        elif with_state and state and state[0] != leg["state"]:
            out.append(f"{where}: {name} is {leg['state']}, not {state[0]}")
    return out


def versions(repos: Mapping[str, Path], log: str) -> dict[str, str]:
    """Which three projects answered: the commit the run was made from, and what that commit pins. Read, never typed."""
    said = {name: (commit, changed) for name, commit, changed in VERSION.findall(log)}
    if not said:
        raise ValueError("the log does not say which version answered; run it with scripts/run_offline.py --repo")
    if changed := [name for name, (_, files) in said.items() if files]:
        raise ValueError(f"{', '.join(changed)} held changes that no commit has, so nobody can run this again")
    out = {name: commit for name, (commit, _) in said.items()}
    for name, commit in list(out.items()):
        read = subprocess.run(["git", "-C", str(repos[name]), "grep", "-hE", "Qntology/.*rev", commit, "--", "*Cargo.toml"], capture_output=True, encoding="utf-8", check=False).stdout
        for project, rev in PINNED.findall(read):
            if project in repos and out.setdefault(project, rev) != rev and project not in said:
                raise ValueError(f"{name} {commit[:8]} pins {project} at two versions")
    return out


def judge(world: World, name: str, card: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """What a relay card shows, and what is missing from it."""
    mine, path = legs(world.benchmarks, name), flow(world, name)
    results, out = round_card.measured_stages(card.get("run"), path, world.base, "run")
    log = world.base / str((card.get("run") or {}).get("log") or "?")
    combination: dict[str, str] = {}
    if log.is_file():
        try:
            combination = versions({project: Path(profile["repo"]) for project, profile in world.profiles.items()}, log.read_text(encoding="utf-8", errors="replace"))
            out += [f"the log does not say which {project} answered" for project in sorted({leg["axis"].partition(".")[0] for leg in mine.values()}) if project not in combination]
        except ValueError as error:
            out.append(str(error))
    seen = {leg: list(results[stage["stage"]]) for leg, stage in zip(mine, path) if stage["stage"] in results}
    broken = next((leg for leg, (passed, total) in seen.items() if passed < total), None)
    blind = [leg for leg in mine if leg not in seen and (broken is None or list(mine).index(leg) < list(mine).index(broken))]
    return {"versions": combination, "seen": seen, "first_broken": broken, "blind_before": blind}, out


def accept(world: World, name: str, file: Path, now: datetime | None = None) -> dict[str, Any]:
    """Takes a relay card over. From then on the benchmark knows who answered, leg by leg, and where it broke first."""
    card = json.loads(file.read_text(encoding="utf-8"))
    found, out = judge(world, name, card)
    if card.get("relay") != name:
        out.append(f"the card is about {card.get('relay')}")
    if out:
        raise ValueError("\n".join(out))
    row = {"card": file.resolve().relative_to(world.base.resolve()).as_posix(), "at": (now or datetime.now(timezone.utc)).isoformat(), **found}
    world.benchmarks[name]["relay"] = row
    return row


def hand_down(tracks: Mapping[str, dict[str, Any]], world: World, leg: str, what: str, now: datetime | None = None) -> str:
    """The failure of a leg goes to the axis that owns it, as a kind that can be brought to life in its world. Returns the axis."""
    row = every_leg(world.benchmarks)[leg]
    if not what.strip():
        raise ValueError("say what kind of failure it is, so that a scenario can bring it back")
    if CASE.search(what):
        raise ValueError("this names a case of the benchmark. Say what kind of failure it is; cases stay with the parent")
    if row["axis"] not in tracks:
        raise ValueError(f"loops/{row['axis']}.json is missing; loop.py start {row['axis']}")
    track = tracks[row["axis"]]
    track["inbox"].append({"from": leg, "what": f"{row['stage']}: {what}", "since": (now or datetime.now(timezone.utc)).isoformat(), "check": None})
    if (track.get("parked") or {}).get("waits_for") == "new-approach":
        track.pop("parked")
    return row["axis"]


def moved(benchmarks: Mapping[str, dict[str, Any]], axis: str, stage: str, because: str) -> list[str]:
    """A repair changed what this stage answers: every relay that runs over it through an app has to be run again."""
    out = []
    for name, bench in benchmarks.items():
        if bench.get("relay") and any(leg["axis"] == axis and leg["stage"] == stage and leg["state"] == APP for leg in bench.get("legs") or []):
            bench["relay"].setdefault("due", []).append(because)
            out.append(name)
    return out


def due(benchmarks: Mapping[str, Mapping[str, Any]]) -> list[tuple[str, str]]:
    """The relays to run now, and why. One that no app answers cannot be moved by a repair: its legs have to be connected first."""
    out = []
    for name, bench in benchmarks.items():
        if bench.get("resting") or bench.get("waits_for") or bench.get("answered_by") in (None, "test program"):
            continue
        if not bench.get("relay"):
            out.append((name, "it was never counted leg by leg"))
        elif bench["relay"].get("due"):
            out.append((name, "changed below it: " + ", ".join(bench["relay"]["due"])))
    return sorted(out, key=lambda row: -sum(leg["state"] == APP for leg in benchmarks[row[0]].get("legs") or []))  # the one most of the projects work in first


def numbers(benchmarks: Mapping[str, Mapping[str, Any]]) -> dict[str, int]:
    known = every_leg(benchmarks).values()
    return {"legs": len(known), "legs_in_app": sum(leg.get("state") == APP for leg in known), "relays_counted": sum(bool(bench.get("relay")) for bench in benchmarks.values())}


def blind_spots(benchmarks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    out = []
    for name, bench in benchmarks.items():
        if not bench.get("legs") or bench.get("resting"):
            continue
        waiting = [f"{leg} {row['stage']} ({row['state']})" for leg, row in legs(benchmarks, name).items() if row["state"] != APP]
        if bench.get("answered_by") == "test program":
            out.append(f"relay {name}: a test program answers, so no repair of a project moves it; connect {', '.join(waiting) or 'it to an app'}")
        elif waiting:
            out.append(f"relay {name}: not in an app: {', '.join(waiting)}")
    return out


def show(world: World, name: str) -> Sequence[str]:
    bench = world.benchmarks[name]
    seen = (bench.get("relay") or {}).get("seen") or {}
    lines = [f"{name}: answered by {bench.get('answered_by')}" + (f"; last counted {bench['relay']['at'][:10]} in {bench['relay']['card']}" if seen else "; never counted leg by leg")]
    for leg, row in legs(world.benchmarks, name).items():
        lines.append(f"  {leg} [{row['state']}] {row['axis']} · {row['stage']}: " + ("%d of %d" % tuple(seen[leg]) if leg in seen else "not measured") + f"\n     truth: {row['truth']}")
    if first := (bench.get("relay") or {}).get("first_broken"):
        lines.append(f"  first broken: {first}; loop.py hand {first} --why \"what kind of failure\"")
    return lines
