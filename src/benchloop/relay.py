"""The parent level: every benchmark is a relay that the three projects run together, put together anew for every item.

A benchmark is an axis like any other, one level above the projects, and walks the same steps with the same checks
(``World.axes`` holds it as ``benchmark.<name>``). What differs is what it may change:

* its own first stage, ``CHOOSE``, is the choice of the way: which libraries take this item, in which order. What a perfect
  choice among the known ways would win is lost by the parent and repaired here, in ``ways/``.
* every other stage is a *leg*, a stage of one of the projects. What even the best way loses is lost by a child. The first
  leg that breaks is handed down as a kind of failure, becomes a check of an N:N scenario there and comes up repaired.

``HARNESS.md`` describes the structure and ``benchmarks/<name>.json`` holds the legs as data; the two are kept in step here.
"""
from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .loop_state import World

PARENT, CHOOSE = "benchmark", "조합 고르기"
APP, CALLED, TEST = "앱", "조합", "시험"
STATES = (APP, CALLED, TEST, "후보", "없음")  # an app answers so, the parent calls the library, only a test program does, not in this relay yet, to be made
RUNNING = STATES[:3]
PROFILE = {"is": "부모. 문항마다 세 라이브러리에서 알맞은 조합을 골라 벤치마크를 풀고, 어디서 처음 깨지는지 찾는다",
           "never": ["세 프로젝트의 일을 대신하지 않는다. 고치는 것은 조합뿐이다", "보조 모델이 답하게 하지 않는다", "벤치마크의 이름이나 사이트를 보고 길을 고르지 않는다"]}
LEVERS = {"rule": "문항에서 바로 보이는 상황으로 방법을 고른다", "sds": "여러 방법의 답을 서로 견주어 고른다",
          "distill": "우리가 만든 세계에서 어느 방법이 나은지 배운 작은 헤드로 고른다", "local-model": None}
PINNED = re.compile(r'Qntology/([\w-]+?)(?:\.git)?"\s*,\s*rev\s*=\s*"([0-9a-f]{40})"')
VERSION = re.compile(r"(?m)^VERSION ([\w-]+) ([0-9a-f]{40})(?: with (\d+) changed files)?$")
ROW = re.compile(r"(?m)^\| `([\w-]+\.\d+)` \| ([^|]+?) · ([^|]+?) \| ([^|]*?) \|(?: ([^|]*?) \|)?\s*$")
# An address or a number of a case: a kind of failure has neither. An address is one without its https:// too, and a number in capitals
CASE = re.compile(r"https?://\S*|\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|gov|edu|info|biz|shop|co\.[a-z]{2}|or\.[a-z]{2})\b|\b[0-9a-f]{12,}\b", re.IGNORECASE)


def known_cases(base: Path) -> set[str]:
    """What the benchmarks of this repository call their cases, as far as it can be told from a word: ``buy_monitor``, not ``008``."""
    out = set()
    for file in base.glob("suites/*/task_catalog.json"):
        tasks = json.loads(file.read_text(encoding="utf-8")).get("tasks") or []
        out |= {str(task.get("id") or "") for task in tasks if isinstance(task, Mapping)}
    return {name.lower() for name in out if len(name) > 4 and re.search(r"[_-]", name)}


def names_a_case(text: str, base: Path) -> str:
    """What in these words names a case of a benchmark, or nothing. A failure goes down as a kind, or the world is built around one page."""
    if found := CASE.search(text):
        return found.group(0)
    cases = known_cases(base)
    return next((word for word in re.findall(r"[\w-]+", text.lower()) if word in cases), "")


def is_parent(key: str) -> bool:
    return key.startswith(PARENT + ".")


def legs(benchmarks: Mapping[str, Mapping[str, Any]], name: str) -> dict[str, dict[str, Any]]:
    """The legs of a benchmark by their name, in the order in which a failure is looked for."""
    return {f"{name}.{number}": dict(leg) for number, leg in enumerate(benchmarks[name].get("legs") or [], 1)}


def every_leg(benchmarks: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {leg: row for name in benchmarks for leg, row in legs(benchmarks, name).items()}


def axes(benchmarks: Mapping[str, Mapping[str, Any]], children: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every benchmark with legs as an axis of the parent. Legs that are not in the relay yet are ideas for another way, not stages."""
    out = {}
    for name, bench in benchmarks.items():
        running = {leg: row for leg, row in legs(benchmarks, name).items() if row.get("state") in RUNNING}
        if not running or bench.get("resting"):
            continue
        flow = [{"stage": CHOOSE, "does": "문항마다 어느 방법으로 풀지 고른다"}] if len(bench.get("ways") or {}) > 1 else []
        for leg, row in running.items():
            stage = next((stage for stage in (children.get(row["axis"]) or {}).get("flow") or [] if stage["stage"] == row["stage"]), {})
            flow.append({"stage": row.get("counted_as") or row["stage"], "leg": leg, "axis": row["axis"], "does": stage.get("does", ""),
                         "trace": stage.get("trace") or [] if row["state"] == APP else [], "substitute": stage.get("substitute") or []})
        out[f"{PARENT}.{name}"] = {
            "name": bench.get("name") or name, "ability": bench.get("ability") or "세 프로젝트가 이어달려 한 문항을 푼다", "only_here": "세 프로젝트를 문항마다 알맞게 맞추는 일은 부모만 한다",
            "flow": flow, "paths": ["ways/"], "levers": bench.get("levers") or LEVERS, "learned": bench.get("learned") or [], "benchmarks": [name],
            "relies_on": list(dict.fromkeys(row["axis"] for row in running.values())),
            **{said: {name: word for row in running.values() for name, word in ((children.get(row["axis"]) or {}).get(said) or {}).items()} for said in ("answered_by", "precision")},
            "scenario": bench.get("scenario") or {"family": "개발용 문항을 방법마다 풀고 마디마다 센다", "command": "scripts/weigh_ways.py", "harder": ["다른 프로젝트의 방법을 하나 더 이어 본다"]}}
    return out


def ways_in(world: World, key: str) -> dict[str, list[str]]:
    """How each stage of a relay is reached: a leg of an app as the app gets there, a called one by the program the parent calls."""
    bench, out = world.benchmarks[key.partition(".")[2]], {}
    known = legs(world.benchmarks, key.partition(".")[2])
    for stage in world.axes[key]["flow"]:
        if stage["stage"] == CHOOSE:
            out[CHOOSE] = [f"{PARENT}:{file}" for file in bench.get("chosen_by") or [] if (world.base / file).is_file()] or [f"{PARENT}: one way for every item"]
            continue
        leg = known[stage["leg"]]
        out[stage["stage"]] = world.ways(leg["axis"])[leg["stage"]] if leg["state"] == APP else [f"{PARENT}: {leg['call']}"] if leg["state"] == CALLED else []
    return out


def problems(world: World) -> list[str]:
    """Where the legs, the profiles, the code and the four documents do not say the same."""
    out: list[str] = []
    known = every_leg(world.benchmarks)
    for name, leg in known.items():
        stage = next((stage for stage in (world.children.get(leg.get("axis") or "") or {}).get("flow") or [] if stage["stage"] == leg.get("stage")), None)
        if stage is None:
            out.append(f"{name}: {leg.get('axis')} · {leg.get('stage')} is not a stage of a profile")
        elif leg.get("state") == APP and not world.ways(leg["axis"])[leg["stage"]]:
            out.append(f"{name} is said to be answered by an app, but no app gets to {leg['axis']} · {leg['stage']}")
        elif leg.get("state") == CALLED and (fault := _not_called(world, leg, stage)):
            out.append(f"{name}: {fault}")
        out += [f"{name}: say how the truth of this leg is known"] if not str(leg.get("truth") or "").strip() else []
        out += [f"{name}: the state is one of {', '.join(STATES)}"] if leg.get("state") not in STATES else []
    for name, bench in world.benchmarks.items():
        for way, row in (bench.get("ways") or {}).items():
            unknown = [leg for leg in row.get("legs") or [] if leg not in known]
            out += [f"benchmarks/{name}.json: the way {way} runs over {', '.join(unknown) or 'no leg'}"] if unknown or not row.get("legs") else []
    parent = world.base / "HARNESS.md"
    if not known or not parent.is_file():
        return out + ([] if not known else ["HARNESS.md is missing, and it is what says why there are legs"])
    out += _differ("HARNESS.md", parent.read_text(encoding="utf-8"), known, with_state=True)
    for project, profile in world.profiles.items():
        file, mine = Path(profile["repo"]) / "HARNESS.md", {name: leg for name, leg in known.items() if leg["axis"].startswith(project + ".")}
        if file.is_file():
            out += _differ(f"{project}/HARNESS.md", file.read_text(encoding="utf-8"), mine, with_state=False)
    return out


def _not_called(world: World, leg: Mapping[str, Any], stage: Mapping[str, Any]) -> str:
    """The parent may call a library directly, but only the code the stage is about, never a copy of it. It need not go in by the same door as the app: what
    has to be the same is the heart behind the doors (main_html answers the benchmark, without_frame the app, and one choice of the text stands behind both)."""
    project = leg["axis"].partition(".")[0]
    file = Path(world.profiles[project]["repo"]) / str(leg.get("call") or "?")
    name = stage["code"].partition("::")[2].split()[-1]
    if not file.is_file():
        return f"call: name the file of the program that the parent calls ({leg.get('call')} is none)"
    text, doors = file.read_text(encoding="utf-8", errors="replace"), {name, *world.products.leads_to(project, stage["code"])}
    return "" if any(re.search(rf"\b{re.escape(door)}\s*\(", text) for door in doors) else f"{leg['call']} does not call {name}, the code of this stage"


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


def who_answered(world: World, key: str, log: Path) -> tuple[dict[str, str], list[str]]:
    """The combination behind a run of a relay, and why it cannot be told."""
    if not log.is_file():
        return {}, []
    try:
        found = versions({project: Path(profile["repo"]) for project, profile in world.profiles.items()}, log.read_text(encoding="utf-8", errors="replace"))
    except ValueError as error:
        return {}, [str(error)]
    wanted = sorted({axis.partition(".")[0] for axis in world.axes[key]["relies_on"]})
    return found, [f"the log does not say which {project} answered" for project in wanted if project not in found]


def leg_of(world: World, key: str, stage: str) -> str:
    """The name of the leg that a stage of a relay is, empty for the parent's own stage."""
    return next((row.get("leg", "") for row in world.axes[key]["flow"] if row["stage"] == stage), "")


def hand_down(tracks: Mapping[str, dict[str, Any]], world: World, leg: str, what: str, now: datetime | None = None) -> str:
    """The failure of a leg goes to the axis that owns it, as a kind that can be brought to life in its world. Returns the axis."""
    row = every_leg(world.benchmarks)[leg]
    if not what.strip():
        raise ValueError("say what kind of failure it is, so that a scenario can bring it back")
    if case := names_a_case(what, world.base):
        raise ValueError(f"this names a case of the benchmark ({case}). Say what kind of failure it is; cases stay with the parent")
    if row["axis"] not in tracks:
        raise ValueError(f"loops/{row['axis']}.json is missing; loop.py start {row['axis']}")
    track = tracks[row["axis"]]
    track["inbox"].append({"from": leg, "what": f"{row['stage']}: {what}", "since": (now or datetime.now(timezone.utc)).isoformat(), "check": None, "trail": [leg]})
    if (track.get("parked") or {}).get("waits_for") == "new-approach":
        track.pop("parked")
    return row["axis"]


def asked(key: str, trail: Iterable[str]) -> bool:
    """Whether a failure on its way through the ring began at a leg of this relay."""
    return any(name.startswith(key.partition(".")[2] + ".") for name in trail)


def runs_over(benchmarks: Mapping[str, Mapping[str, Any]], key: str, axis: str, stages: Iterable[str]) -> bool:
    """Whether the app answers this relay at one of these stages of the axis. A leg may be counted under the name of a stage above it: the assignment of
    premium-discount is counted as 필드에 배정 of logis-center, and a repair there called nobody for three rounds (IL-057, IL-063, IL-065)."""
    named = set(stages)
    return any((leg["axis"] == axis and leg["stage"] in named or leg.get("counted_as") in named) and leg.get("state") == APP
               for leg in legs(benchmarks, key.partition(".")[2]).values())


def waits_for(tracks: Mapping[str, Mapping[str, Any]], key: str) -> list[str]:
    """The children that still work on what this relay handed down. Until they are done it would only measure the same again. One that has run out of
    layers works on nothing: it keeps the request and calls when a repair comes after all, and the relay goes on with its other legs."""
    return [child for child, track in tracks.items() if (track.get("parked") or {}).get("waits_for") != "new-approach"
            and any(asked(key, item.get("trail") or [item["from"]]) for item in [*(track.get("inbox") or []), *((track.get("round") or {}).get("for") or [])])]


def numbers(benchmarks: Mapping[str, Mapping[str, Any]], tracks: Mapping[str, Mapping[str, Any]]) -> dict[str, int]:
    known = every_leg(benchmarks).values()
    return {"legs": len(known), "legs_in_app": sum(leg.get("state") == APP for leg in known), "legs_called": sum(leg.get("state") == CALLED for leg in known),
            "relays_counted": sum(is_parent(key) and bool(track.get("seen")) for key, track in tracks.items()),
            "ways": sum(len(bench.get("ways") or {}) for bench in benchmarks.values())}


def blind_spots(benchmarks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    out = []
    for name, bench in benchmarks.items():
        if bench.get("resting"):
            out.append(f"{PARENT}.{name} rests: {bench['resting']}")
            continue
        if not bench.get("legs"):
            over = f"it is to run over the legs of {bench['legs_as']} and was never answered" if bench.get("legs_as") else "nobody has said which stages of the projects it runs over"
            out.append(f"{PARENT}.{name}: {over}, so no failure of it goes down to a project")
            continue
        rows = legs(benchmarks, name)
        only_test = [f"{leg} {row['stage']}" for leg, row in rows.items() if row["state"] == TEST]
        ideas = [f"{leg} {row['stage']} ({row['state']})" for leg, row in rows.items() if row["state"] not in RUNNING]
        parts = [f"only a test program answers {', '.join(only_test)}, so no repair of a project moves it"] if only_test else []
        parts += ["one way is known, so nobody knows what another combination would give"] if len(bench.get("ways") or {}) < 2 else []
        parts += [f"not in the relay: {', '.join(ideas)}"] if ideas else []
        if parts:
            out.append(f"{PARENT}.{name}: " + "; ".join(parts))
    return out
